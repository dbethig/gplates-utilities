from pygplates import (
    FeatureCollection,
    Feature,
    RotationModel,
    ReconstructSnapshot,
    PropertyName,
    FeatureType,
    reverse_reconstruct,
)
from pygplates import (
    PointOnSphere,
    MultiPointOnSphere,
    PolylineOnSphere,
    PolygonOnSphere,
    GreatCircleArc,
    Vector3D,
    GeometryOnSphere,
    GpmlPlateId,
    Enumeration,
    EnumerationType,
    GeoTimeInstant,
    GpmlIrregularSampling,
    GpmlTimeSample,
    GpmlFiniteRotation,
    FiniteRotation,
)

from ..line_splitter import split_line_by
from ..plate_splitter import split_plate_by_line
from .rift import (
    _determine_side_of_rift,
    _split_point_features,
    _split_polyline_features,
    _split_polygon_features,
    recreate_reconstructable_feature_with_method,
)


def get_next_unique_plate_id(rotation_features: FeatureCollection) -> int:
    """
    Find the next available unique PlateID by finding the maximum PlateID
    in the rotation model and returning max + 1.

    Args:
        rotation_features: FeatureCollection containing rotation data

    Returns:
        int: Next unique PlateID (max existing + 1)
    """
    max_plate_id = 0

    for rotation_feature in rotation_features:
        try:
            fixed_id, moving_id, samples = rotation_feature.get_total_reconstruction_pole()
            if moving_id > max_plate_id:
                max_plate_id = moving_id
        except Exception:
            continue

    return max_plate_id + 1


def update_rotation_hierarchy_at_split(
    rotation_features: FeatureCollection,
    plate_id: int,
    new_fixed_id: int,
    split_time: float,
) -> list[Feature]:
    """
    Update the rotation hierarchy for a plate at a split time by modifying
    existing rotation features in-place.

    For samples at times <= split_time (towards present): update fixed_id to new_fixed_id
    For samples at times > split_time (in the past): keep original fixed_id

    For example, if plate 200 currently follows plate 100:
        200  0.0   ...  100
        200 2000.0 ...  100

    After calling with new_fixed_id=0 and split_time=1900:
        200  0.0   ...  000  (updated - towards present)
        200 1900.0 ...  000  (inserted at split time with new fixed_id)
        200 1900.0 ...  100  (inserted at split time with old fixed_id)
        200 2000.0 ...  100  (unchanged - in the past)

    Args:
        rotation_features: FeatureCollection containing rotation data
        plate_id: The plate ID to update
        new_fixed_id: The new fixed plate ID to use from split_time onwards
        split_time: Time at which the hierarchy change occurs (Ma)

    Returns:
        list[Feature]: Modified rotation features (replaces originals for this plate_id)
    """
    # Find existing rotation features for this plate_id
    existing_features = []
    for rotation in rotation_features:
        try:
            fixed_id, moving_id, samples = rotation.get_total_reconstruction_pole()
            if moving_id == plate_id:
                existing_features.append((fixed_id, samples, rotation))
        except Exception:
            continue

    if not existing_features:
        # No existing rotation features for this plate, create identity rotations
        return [
            Feature.create_total_reconstruction_sequence(
                new_fixed_id,
                plate_id,
                GpmlIrregularSampling([
                    GpmlTimeSample(
                        GpmlFiniteRotation(FiniteRotation.create_identity_rotation()),
                        0.0
                    ),
                    GpmlTimeSample(
                        GpmlFiniteRotation(FiniteRotation.create_identity_rotation()),
                        split_time
                    ),
                ]),
            )
        ]

    # Build rotation model to get interpolated rotation at split time
    rotation_model = RotationModel([f for f in rotation_features])

    # Get the rotation at split time for this plate relative to the new_fixed_id
    # We need the rotation relative to the new fixed plate, not the anchor
    if new_fixed_id == 0:
        split_rotation = rotation_model.get_rotation(split_time, plate_id)
    else:
        # Get rotation of plate_id relative to new_fixed_id
        plate_to_anchor = rotation_model.get_rotation(split_time, plate_id)
        new_fixed_to_anchor = rotation_model.get_rotation(split_time, new_fixed_id)
        # plate relative to new_fixed = (new_fixed_to_anchor)^-1 * plate_to_anchor
        split_rotation = new_fixed_to_anchor.get_inverse() * plate_to_anchor

    # Collect all samples from all features for this plate
    old_fixed_id = existing_features[0][0]
    all_samples = []
    for fixed_id, samples, _ in existing_features:
        for sample in samples:
            all_samples.append((sample.get_time(), sample.get_value(), fixed_id))

    # Sort by time (ascending: 0 -> oldest)
    all_samples.sort(key=lambda x: x[0])

    # Split samples into before and after split_time
    samples_before_split = []  # time < split_time (towards present, use new_fixed_id)
    samples_after_split = []   # time > split_time (in the past, keep old_fixed_id)

    for time, value, orig_fixed_id in all_samples:
        if time < split_time:
            samples_before_split.append((time, value))
        elif time > split_time:
            samples_after_split.append((time, value))
        # Samples exactly at split_time are handled below

    new_features = []

    # Create feature for times from present to split_time (new hierarchy)
    new_hierarchy_samples = []
    for time, value in samples_before_split:
        new_hierarchy_samples.append(GpmlTimeSample(value, time))
    # Add sample at split_time with the interpolated rotation
    new_hierarchy_samples.append(GpmlTimeSample(GpmlFiniteRotation(split_rotation), split_time))

    if new_hierarchy_samples:
        new_features.append(
            Feature.create_total_reconstruction_sequence(
                new_fixed_id,
                plate_id,
                GpmlIrregularSampling(new_hierarchy_samples),
            )
        )

    # Create feature for times from split_time to oldest (old hierarchy)
    old_hierarchy_samples = []
    # Add sample at split_time with identity rotation (relative to old fixed plate)
    old_hierarchy_samples.append(
        GpmlTimeSample(GpmlFiniteRotation(FiniteRotation.create_identity_rotation()), split_time)
    )
    for time, value in samples_after_split:
        old_hierarchy_samples.append(GpmlTimeSample(value, time))

    if len(old_hierarchy_samples) > 1:  # Need at least 2 samples
        new_features.append(
            Feature.create_total_reconstruction_sequence(
                old_fixed_id,
                plate_id,
                GpmlIrregularSampling(old_hierarchy_samples),
            )
        )

    return new_features


def determine_plate_id_from_cratons(
    cratons: list[Feature],
    rotation_features: FeatureCollection
) -> tuple[int, bool, dict]:
    """
    Determine the PlateID to use based on a list of cratons.

    If cratons exist, extracts their PlateIDs:
    - If all cratons have the same PlateID, use that
    - If multiple PlateIDs exist, use the lowest PlateID and warn

    If no cratons, generates a new unique PlateID.

    Args:
        cratons: List of craton features assigned to this side
        rotation_features: FeatureCollection containing rotation data

    Returns:
        tuple: (plate_id, is_new, metadata)
            - plate_id: int - The PlateID to use
            - is_new: bool - Whether this is a newly generated PlateID
            - metadata: dict - Contains:
                - 'source': 'craton' or 'generated'
                - 'craton_name': str (if source='craton')
                - 'cratons': list[Feature] (if source='craton')
                - 'warnings': list[str] (if multiple PlateIDs conflict)
    """
    if not cratons:
        # No cratons, generate new unique PlateID
        new_plate_id = get_next_unique_plate_id(rotation_features)
        return new_plate_id, True, {
            'source': 'generated',
            'warnings': []
        }

    # Extract PlateIDs from all cratons
    craton_plate_ids = {}  # plate_id -> list of craton features
    for craton in cratons:
        try:
            plate_id = craton.get_reconstruction_plate_id()
            if plate_id not in craton_plate_ids:
                craton_plate_ids[plate_id] = []
            craton_plate_ids[plate_id].append(craton)
        except Exception:
            continue

    if not craton_plate_ids:
        # No valid PlateIDs found, generate new one
        new_plate_id = get_next_unique_plate_id(rotation_features)
        return new_plate_id, True, {
            'source': 'generated',
            'warnings': ['No valid PlateIDs found in cratons']
        }

    # Get unique PlateIDs
    unique_plate_ids = list(craton_plate_ids.keys())

    if len(unique_plate_ids) == 1:
        # Single PlateID, no conflict
        plate_id = unique_plate_ids[0]
        return plate_id, False, {
            'source': 'craton',
            'craton_name': craton_plate_ids[plate_id][0].get_name() or f"Craton {plate_id}",
            'cratons': craton_plate_ids[plate_id],
            'warnings': []
        }

    # Multiple PlateIDs - select lowest
    primary_plate_id = min(unique_plate_ids)
    primary_cratons = craton_plate_ids[primary_plate_id]

    # Build warning about conflict
    warnings = []
    warnings.append(f"Multiple PlateIDs found: {sorted(unique_plate_ids)}")
    warnings.append(f"Using lowest PlateID: {primary_plate_id}")
    for pid in unique_plate_ids:
        if pid != primary_plate_id:
            craton_names = [c.get_name() or f"Craton {pid}" for c in craton_plate_ids[pid]]
            warnings.append(f"  - Cratons with PlateID {pid} will be updated: {', '.join(craton_names)}")

    return primary_plate_id, False, {
        'source': 'craton',
        'craton_name': primary_cratons[0].get_name() or f"Craton {primary_plate_id}",
        'cratons': primary_cratons,
        'all_cratons': cratons,
        'warnings': warnings
    }


def validate_cratons_not_split(
    cratons: list[Feature],
    rift: Feature,
    rotation_model: RotationModel,
    split_time: float
) -> tuple[bool, list[str]]:
    """
    Validate that no craton is split by the rift line using geometric intersection tests.

    Args:
        cratons: List of craton features to check
        rift: The rift line feature
        rotation_model: Rotation model for reconstruction
        split_time: Time at which to test for splitting

    Returns:
        tuple: (is_valid, list_of_problematic_craton_names)
            - is_valid: bool - True if no cratons are split
            - list_of_problematic_craton_names: List of craton names that are split
    """
    if not cratons:
        return True, []

    problematic_cratons = []

    # Reconstruct rift to split time
    rift_snapshot = ReconstructSnapshot([rift], rotation_model, split_time)
    rift_geometries = rift_snapshot.get_reconstructed_geometries()

    if not rift_geometries:
        # Can't validate without rift geometry
        return True, []

    rift_geometry = rift_geometries[0].get_reconstructed_geometry()

    if not isinstance(rift_geometry, PolylineOnSphere):
        # Invalid rift geometry
        return True, []

    # Reconstruct cratons to split time
    craton_snapshot = ReconstructSnapshot(cratons, rotation_model, split_time)
    craton_geometries = [
        rg.get_reconstructed_geometry()
        for rg in craton_snapshot.get_reconstructed_geometries(
            same_order_as_reconstructable_features=True
        )
    ]

    # Check each craton
    for craton, geometry in zip(cratons, craton_geometries):
        if not isinstance(geometry, PolygonOnSphere):
            continue

        try:
            # Use plate splitter to test if rift splits the craton
            split_polygons = split_plate_by_line(geometry, rift_geometry)

            # If we get more than one polygon, the craton is split
            if len(split_polygons) > 1:
                craton_name = craton.get_name() or f"Craton {craton.get_reconstruction_plate_id()}"
                problematic_cratons.append(craton_name)
        except Exception:
            # If splitting fails, assume not split
            continue

    is_valid = len(problematic_cratons) == 0
    return is_valid, problematic_cratons


def update_craton_parent_plate(
    craton: Feature,
    target_plate_id: int,
    split_time: float
) -> Feature:
    """
    Update a craton's reconstruction plate ID to reference a new parent plate.

    Simply updates the craton's reconstruction_plate_id property, which changes
    its reference frame. The craton will now move with the new parent plate.

    Args:
        craton: The craton feature to update
        target_plate_id: The new parent PlateID
        split_time: The time of the rifting event

    Returns:
        Feature: Updated craton feature
    """
    # Clone the craton to avoid modifying the original
    updated_craton = craton.clone()

    # Update the reconstruction plate ID
    updated_craton.set_reconstruction_plate_id(target_plate_id)

    # Update valid time to start at split_time (end_time is 0 for present day)
    updated_craton.set_valid_time(split_time, 0.0)

    return updated_craton


def continental_rift(
    crust_features: list[Feature],
    rift: Feature,
    cratons_left: list[Feature],
    cratons_right: list[Feature],
    rotation_features: FeatureCollection,
    split_time: float,
    *,
    left_name: str = "Continental Crust Left",
    right_name: str = "Continental Crust Right",
    generate_mor: bool = False,
    use_topologies: bool = False,
) -> tuple[FeatureCollection, FeatureCollection]:
    """
    Model continental rifting with intelligent PlateID assignment based on cratons.

    This function splits continental crust features along a rift line, automatically
    determining PlateIDs based on which cratons are present on each side. If a side
    contains cratons, it inherits the craton's PlateID. If no cratons are present,
    a new unique PlateID is generated.

    Args:
        crust_features: List of continental crust features to be split
        rift: The rift line feature defining the rifting boundary
        cratons_left: List of craton features assigned to the left side
        cratons_right: List of craton features assigned to the right side
        rotation_features: FeatureCollection containing rotation data
        split_time: Time at which rifting occurs (Ma)
        left_name: Base name for left side split features
        right_name: Base name for right side split features
        generate_mor: Whether to generate a Mid-Ocean Ridge from the rift
        use_topologies: Whether to use topological networks (unused)

    Returns:
        tuple: (feature_collection, rotation_collection)
            - feature_collection: FeatureCollection with split crust and updated cratons
            - rotation_collection: FeatureCollection with new rotation features

    Raises:
        ValueError: If validation fails (e.g., different original PlateIDs, cratons split by rift)
    """
    if not crust_features:
        return FeatureCollection(), FeatureCollection()

    # Validate that all crust features have the same reconstruction plate ID
    plate_ids = [
        f.get_reconstruction_plate_id()
        for f in crust_features
        if f.get_reconstruction_method() == "ByPlateId"
    ]
    if not plate_ids:
        raise ValueError("At least one crust feature must have a ByPlateId reconstruction method")

    original_plate_id = plate_ids[0]
    if not all(
        f.get_reconstruction_plate_id() == original_plate_id
        for f in crust_features
        if f.get_reconstruction_method() == "ByPlateId"
    ) or not all(
        f.get_left_plate() == original_plate_id or f.get_right_plate() == original_plate_id
        for f in crust_features
        if f.get_reconstruction_method()
        in [
            "HalfStageRotation",
            "HalfStageRotationVersion2",
            "HalfStageRotationVersion3",
        ]
    ):
        raise ValueError(
            "All crust features must have the same reconstruction plate ID"
        )

    # Validate that no craton overlaps between left and right
    craton_left_ids = set(id(c) for c in cratons_left)
    craton_right_ids = set(id(c) for c in cratons_right)
    if craton_left_ids & craton_right_ids:
        raise ValueError("Same craton cannot be assigned to both left and right sides")

    # Build preliminary rotation model for validation
    prelim_rotation_model = RotationModel([f for f in rotation_features])

    # Validate that no craton is split by the rift
    all_cratons = cratons_left + cratons_right
    is_valid, problematic_cratons = validate_cratons_not_split(
        all_cratons, rift, prelim_rotation_model, split_time
    )
    if not is_valid:
        craton_names = ", ".join(problematic_cratons)
        raise ValueError(
            f"The following cratons are split by the rift line: {craton_names}. "
            "Please adjust the rift or craton geometry."
        )

    # Determine PlateIDs for each side
    # NOTE: _determine_side_of_rift() returns opposite orientation, so we swap the inputs
    # to get the correct assignment without needing to swap everything afterwards
    right_plate_id, right_is_new, right_metadata = determine_plate_id_from_cratons(
        cratons_left, rotation_features
    )
    left_plate_id, left_is_new, left_metadata = determine_plate_id_from_cratons(
        cratons_right, rotation_features
    )

    # Update rotation hierarchy based on which cratons are changing their fixed plate
    # Logic:
    # - The PRIMARY PlateID (lowest) on each side becomes independent (fixed to 0) if it's
    #   splitting off from the original plate hierarchy
    # - OTHER cratons in the same half now follow the PRIMARY PlateID instead of the original
    # - Cratons staying with the original plate hierarchy don't need rotation updates

    # Track which plate IDs are being modified (their rotation features will be replaced)
    modified_plate_ids = set()
    replacement_features = []

    # Determine which side is "staying" with the original plate and which is "leaving"
    # The side with the original_plate_id stays, the other side leaves
    left_is_leaving = left_plate_id != original_plate_id
    right_is_leaving = right_plate_id != original_plate_id

    # Process the "leaving" side - it needs rotation hierarchy updates
    if left_is_leaving:
        # The left side is separating from the original hierarchy
        # The primary PlateID (left_plate_id) now follows anchor (0)
        modified_plate_ids.add(left_plate_id)
        replacement_features.extend(
            update_rotation_hierarchy_at_split(
                rotation_features, left_plate_id, 0, split_time
            )
        )
        # Other cratons on this side now follow the primary PlateID
        # (Note: cratons_right due to swap, see line 458-463)
        for craton in cratons_right:
            craton_plate_id = craton.get_reconstruction_plate_id()
            if craton_plate_id != left_plate_id:
                modified_plate_ids.add(craton_plate_id)
                replacement_features.extend(
                    update_rotation_hierarchy_at_split(
                        rotation_features, craton_plate_id, left_plate_id, split_time
                    )
                )

    if right_is_leaving:
        # The right side is separating from the original hierarchy
        # The primary PlateID (right_plate_id) now follows anchor (0)
        modified_plate_ids.add(right_plate_id)
        replacement_features.extend(
            update_rotation_hierarchy_at_split(
                rotation_features, right_plate_id, 0, split_time
            )
        )
        # Other cratons on this side now follow the primary PlateID
        # (Note: cratons_left due to swap, see line 458-463)
        for craton in cratons_left:
            craton_plate_id = craton.get_reconstruction_plate_id()
            if craton_plate_id != right_plate_id:
                modified_plate_ids.add(craton_plate_id)
                replacement_features.extend(
                    update_rotation_hierarchy_at_split(
                        rotation_features, craton_plate_id, right_plate_id, split_time
                    )
                )

    # Build a complete rotation collection for internal use (geometry splitting)
    # This includes all original features EXCEPT modified ones, plus replacements
    complete_rc = FeatureCollection()
    for rotation in rotation_features:
        try:
            _, moving_id, _ = rotation.get_total_reconstruction_pole()
            if moving_id not in modified_plate_ids:
                complete_rc.add(rotation)
        except Exception:
            # Keep non-rotation features as-is
            complete_rc.add(rotation)
    complete_rc.add(replacement_features)

    # Build output rotation collection with ONLY modified features
    # The UI will use replace_sequences_in_file() to update only these plates
    output_rc = FeatureCollection()
    output_rc.add(replacement_features)

    # Build rotation model with complete rotations for geometry splitting
    rotation_model = RotationModel([f for f in complete_rc])

    # Get rift geometry at split time
    rift_snapshot = ReconstructSnapshot([rift], rotation_model, split_time)
    rift_geometry = rift_snapshot.get_reconstructed_geometries()[
        0
    ].get_reconstructed_geometry()

    if not isinstance(rift_geometry, PolylineOnSphere):
        raise TypeError("Rift feature must have PolylineOnSphere geometry")

    # Get crust feature geometries at split time
    crust_snapshot = ReconstructSnapshot(crust_features, rotation_model, split_time)
    crust_geometries = [
        rg.get_reconstructed_geometry()
        for rg in crust_snapshot.get_reconstructed_geometries(
            same_order_as_reconstructable_features=True
        )
    ]

    output_fc = FeatureCollection()

    # Split each crust feature
    for feature, geometry in zip(crust_features, crust_geometries):
        feature_start, feature_end = feature.get_valid_time()
        feature_name = feature.get_name()

        # Split the feature based on its geometry type
        if isinstance(geometry, (PointOnSphere, MultiPointOnSphere)):
            left_features, right_features = _split_point_features(
                feature,
                geometry,
                rift_geometry,
                feature_name,
                feature_end,
                split_time,
                original_plate_id,
                left_plate_id,
                right_plate_id,
                rotation_model,
            )
        elif isinstance(geometry, PolylineOnSphere):
            left_features, right_features = _split_polyline_features(
                feature,
                geometry,
                rift_geometry,
                feature_name,
                feature_end,
                split_time,
                original_plate_id,
                left_plate_id,
                right_plate_id,
                rotation_model,
            )
        elif isinstance(geometry, PolygonOnSphere):
            left_features, right_features = _split_polygon_features(
                feature,
                geometry,
                rift_geometry,
                feature_name,
                feature_end,
                split_time,
                original_plate_id,
                left_plate_id,
                right_plate_id,
                rotation_model,
            )
        else:
            left_features, right_features = [], []
            # Unsupported geometry type, skip
            continue

        # Rename features with custom names (splitting functions add " Left" and " Right")
        # NOTE: Since we swapped the PlateIDs at source (lines 342-347) to correct for
        # opposite orientation from _determine_side_of_rift(), we also need to swap names
        # so that the name matches the PlateID assignment
        for left_feature in left_features:
            left_feature.set_name(right_name)  # Swapped to match PlateID swap
        for right_feature in right_features:
            right_feature.set_name(left_name)  # Swapped to match PlateID swap

        all_split_features = left_features + right_features
        output_fc.add(all_split_features)

    # NOTE: Cratons are NOT modified or recreated
    # They remain in their original feature collections with their existing PlateIDs
    # The continental crust splits and gets assigned PlateIDs based on which cratons are present

    # Generate MOR if requested
    if generate_mor:
        output_fc.add(
            Feature.create_reconstructable_feature(
                FeatureType.gpml_mid_ocean_ridge,
                rift_geometry,
                f"MOR {split_time:.2f}",
                valid_time=(split_time, GeoTimeInstant.create_distant_future()),
                other_properties=[
                    (
                        PropertyName.gpml_reconstruction_method,
                        Enumeration(
                            EnumerationType.create_gpml(
                                "ReconstructionMethodEnumeration"
                            ),
                            "HalfStageRotationVersion3",
                        ),
                    ),
                    (PropertyName.gpml_left_plate, GpmlPlateId(left_plate_id)),
                    (PropertyName.gpml_right_plate, GpmlPlateId(right_plate_id)),
                ],
                reverse_reconstruct=(rotation_model, GeoTimeInstant(split_time)),
            )
        )

    return output_fc, output_rc
