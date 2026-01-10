import logging
from datetime import datetime
from os import path
from typing import Optional

from pygplates import (
    Feature,
    FeatureCollection,
    GpmlIrregularSampling,
    GpmlTimeSample,
    FiniteRotation,
    GpmlFiniteRotation,
    GpmlPlateId,
    PropertyName,
    FeatureReturn,
    RotationModel,
    PointOnSphere,
)

from .utils import get_all_reconstruction_plate_ids

logger = logging.getLogger(__name__)


def create_initial_rotations(
    features: list[Feature],
    start_time: float,
    end_time: float,
    fixed_plate_id: int = 0,
):
    """
    Create initial rotation features for the given features.

    Args:
        features: List of features to create rotations for
        start_time: Start time in Ma
        end_time: End time in Ma
        fixed_plate_id: Fixed/conjugate plate ID (default: 0 for anchor plate)

    Returns:
        FeatureCollection containing the rotation features
    """
    plate_ids = get_all_reconstruction_plate_ids(features)
    property_value = GpmlFiniteRotation(FiniteRotation.create_identity_rotation())
    return FeatureCollection(
        [
            Feature.create_total_reconstruction_sequence(
                fixed_plate_id,
                id,
                GpmlIrregularSampling(
                    [
                        GpmlTimeSample(property_value, end_time),
                        GpmlTimeSample(property_value, start_time),
                    ]
                ),
            )
            for id in plate_ids
        ]
    )


# assumes no rotations after end_time
def replace_final_rotation(rotations: FeatureCollection, end_time: float = 0):
    plate_ids = set(
        [
            f.get(PropertyName.gpml_moving_reference_frame).get_value().get_plate_id()
            for f in rotations
        ]
    )

    min_plate_time = {}
    for plate_id in plate_ids:
        features = rotations.get(
            lambda f: f.get(PropertyName.gpml_moving_reference_frame)
            .get_value()
            .get_plate_id()
            == plate_id,
            FeatureReturn.all,
        )
        ref_id, _, samples = features[0].get_total_reconstruction_pole()
        samples.sort(lambda ts: -ts.get_time())
        min_plate_time[plate_id] = {
            "feature": features[0],
            "ref_id": ref_id,
            "samples": samples,
            "prev_feature": features[0],
            "prev_ref_id": ref_id,
            "prev_samples": samples,
        }
        for feature in features[1:]:
            ref_id, _, samples = feature.get_total_reconstruction_pole()
            samples.sort(lambda ts: -ts.get_time())
            if (
                samples[-1].get_time()
                < min_plate_time[plate_id]["samples"][-1].get_time()
            ):
                min_plate_time[plate_id] = {
                    "feature": feature,
                    "ref_id": ref_id,
                    "samples": samples,
                    "prev_feature": min_plate_time[plate_id]["feature"],
                    "prev_ref_id": min_plate_time[plate_id]["prev_ref_id"],
                    "prev_samples": min_plate_time[plate_id]["prev_samples"],
                }
            elif (
                samples[-1].get_time()
                < min_plate_time[plate_id]["prev_samples"][-1].get_time()
            ):
                min_plate_time[plate_id] = {
                    "prev_feature": feature,
                    "prev_ref_id": ref_id,
                    "prev_samples": samples,
                }

    fc = FeatureCollection(rotations.get(lambda x: True, FeatureReturn.all))
    for plate_id, plate_data in min_plate_time.items():
        if plate_data["samples"][-1].get_time() != end_time:
            if len(plate_data["samples"]) > 1:
                plate_data["samples"].append(
                    GpmlTimeSample(plate_data["samples"][-2].get_value(), end_time)
                )
                plate_data["samples"].sort(lambda ts: ts.get_time())
                feature = fc.get(
                    lambda f: f.get_feature_id()
                    == plate_data["feature"].get_feature_id()
                )
                feature.set_total_reconstruction_pole(
                    plate_data["ref_id"], plate_id, plate_data["samples"]
                )
            else:
                plate_data["prev_samples"].append(
                    GpmlTimeSample(plate_data["prev_samples"][-1].get_value(), end_time)
                )
                plate_data["prev_samples"].sort(lambda ts: ts.get_time())
                feature = fc.get(
                    lambda f: f.get_feature_id()
                    == plate_data["prev_feature"].get_feature_id()
                )
                feature.set_total_reconstruction_pole(
                    plate_data["prev_ref_id"], plate_id, plate_data["prev_samples"]
                )
        else:
            if len(plate_data["samples"]) > 1:
                plate_data["samples"][-1] = GpmlTimeSample(
                    plate_data["samples"][-2].get_value(), end_time
                )
                plate_data["samples"].sort(lambda ts: ts.get_time())
                feature = fc.get(
                    lambda f: f.get_feature_id()
                    == plate_data["feature"].get_feature_id()
                )
                feature.set_total_reconstruction_pole(
                    plate_data["ref_id"], plate_id, plate_data["samples"]
                )
            else:
                plate_data["prev_samples"][-1] = GpmlTimeSample(
                    plate_data["prev_samples"][-1].get_value(), end_time
                )
                plate_data["prev_samples"].sort(lambda ts: ts.get_time())
                feature = fc.get(
                    lambda f: f.get_feature_id()
                    == plate_data["prev_feature"].get_feature_id()
                )
                feature.set_total_reconstruction_pole(
                    plate_data["prev_ref_id"], plate_id, plate_data["prev_samples"]
                )

    return fc


def split_rotation_features_by_plate_id(
    rotations: FeatureCollection,
    old_plate_id: int,
    new_plate_id: int,
    split_time: float,
) -> list[Feature]:
    oldest_time = split_time
    youngest_time = split_time
    for rotation in rotations:
        _, rplate_id, sequence = rotation.get_total_reconstruction_pole()
        sequence.sort(lambda ts: ts.get_time())
        if rplate_id == old_plate_id:
            oldest_time = max(sequence[-1].get_time(), oldest_time)
            youngest_time = min(sequence[0].get_time(), youngest_time)

    rotationsModel = RotationModel(rotations)

    # Already relative to default anchor_plate (0)
    split_rotation = rotationsModel.get_rotation(split_time, old_plate_id)

    rc = [
        Feature.create_total_reconstruction_sequence(
            0,
            new_plate_id,
            GpmlIrregularSampling(
                [
                    GpmlTimeSample(GpmlFiniteRotation(split_rotation), youngest_time),
                    GpmlTimeSample(GpmlFiniteRotation(split_rotation), split_time),
                ]
            ),
        ),
        Feature.create_total_reconstruction_sequence(
            old_plate_id,
            new_plate_id,
            GpmlIrregularSampling(
                [
                    GpmlTimeSample(
                        GpmlFiniteRotation(FiniteRotation.create_identity_rotation()),
                        split_time,
                    )
                ]
            ),
        ),
    ]
    if oldest_time != split_time:
        rc.append(
            Feature.create_total_reconstruction_sequence(
                old_plate_id,
                new_plate_id,
                GpmlIrregularSampling(
                    [
                        GpmlTimeSample(
                            GpmlFiniteRotation(
                                FiniteRotation.create_identity_rotation()
                            ),
                            oldest_time,
                        )
                    ]
                ),
            )
        )
    return rc


def create_new_rotation_plate(
    features: list[Feature],
    rotations: FeatureCollection,
    new_plate_id: int,
    split_time: float,
):
    if len(set([f.get_reconstruction_plate_id() for f in features])) > 1:
        raise ValueError(f"Features must all have the same plateId")

    fc = FeatureCollection()
    for feature in features:
        copy = feature.clone()
        copy.set_reconstruction_plate_id(new_plate_id)
        fc.add(copy)

    plateId = features[0].get_reconstruction_plate_id()

    max_time = split_time
    for rotation in rotations:
        _, rplate_id, sequence = rotation.get_total_reconstruction_pole()
        sequence.sort(lambda ts: ts.get_time())
        if rplate_id == plateId:
            max_time = max(sequence[-1].get_time(), max_time)

    new_rc = split_rotation_features_by_plate_id(
        rotations, plateId, new_plate_id, split_time
    )

    rc = rotations.clone()
    rc.add(new_rc)

    return fc, rc


def change_fixed_plate(
    rotations: FeatureCollection,
    moving_plate_ids: list[int],
    new_fixed_plate_id: int,
    start_time: Optional[float] = None,
    end_time: Optional[float] = None,
) -> FeatureCollection:
    """
    Change the fixed plate ID for specific moving plates within a time range.

    Args:
        rotations: FeatureCollection containing rotation features
        moving_plate_ids: List of moving plate IDs to update
        new_fixed_plate_id: New fixed plate ID
        start_time: Start time (Ma) for the change (None = oldest time)
        end_time: End time (Ma) for the change (None = youngest time)

    Returns:
        Updated FeatureCollection
    """
    updated_fc = FeatureCollection()

    logger.info(f"change_fixed_plate: Moving plates to update: {moving_plate_ids}")
    logger.info(f"change_fixed_plate: New fixed plate ID: {new_fixed_plate_id}")
    logger.info(f"change_fixed_plate: Time range: {start_time} to {end_time} Ma")
    feature_count = 0

    for feature in rotations:
        try:
            fixed_id, moving_id, samples = feature.get_total_reconstruction_pole()
            samples_list = list(samples)
            logger.info(f"change_fixed_plate: Feature moving_id={moving_id}, fixed_id={fixed_id}, num_samples={len(samples_list)}")

            # If this moving plate should be updated
            if moving_id in moving_plate_ids:
                # Filter samples by time range if specified
                if start_time is not None or end_time is not None:
                    # Separate samples into those within and outside the time range
                    samples_in_range = []
                    samples_outside_range = []

                    for sample in samples_list:
                        sample_time = sample.get_time()
                        in_range = True

                        if start_time is not None and sample_time > start_time:
                            in_range = False
                        if end_time is not None and sample_time < end_time:
                            in_range = False

                        if in_range:
                            samples_in_range.append(sample)
                        else:
                            samples_outside_range.append(sample)

                    # Create new feature with updated fixed plate for samples in range
                    if samples_in_range:
                        new_feature = Feature.create_total_reconstruction_sequence(
                            new_fixed_plate_id, moving_id, GpmlIrregularSampling(samples_in_range)
                        )
                        updated_fc.add(new_feature)
                        logger.info(f"change_fixed_plate: Updated plate {moving_id} from fixed={fixed_id} to fixed={new_fixed_plate_id} for {len(samples_in_range)} samples in range")

                    # Keep original feature for samples outside range
                    if samples_outside_range:
                        original_feature = Feature.create_total_reconstruction_sequence(
                            fixed_id, moving_id, GpmlIrregularSampling(samples_outside_range)
                        )
                        updated_fc.add(original_feature)
                        logger.info(f"change_fixed_plate: Kept original fixed={fixed_id} for {len(samples_outside_range)} samples outside range")
                else:
                    # No time range specified, update all samples
                    new_feature = Feature.create_total_reconstruction_sequence(
                        new_fixed_plate_id, moving_id, GpmlIrregularSampling(samples_list)
                    )
                    updated_fc.add(new_feature)
                    logger.info(f"change_fixed_plate: Updated plate {moving_id} from fixed={fixed_id} to fixed={new_fixed_plate_id}")
            else:
                # Keep original feature
                updated_fc.add(feature)
        except (ValueError, AttributeError) as e:
            # If can't read as rotation pole, keep original
            logger.warning(f"Could not read feature as rotation pole, keeping original: {e}")
            updated_fc.add(feature)
        feature_count += 1

    logger.info(f"change_fixed_plate: Processed {feature_count} features")
    return updated_fc


def write_grot_file(
    rotation_features: FeatureCollection,
    output_path: str,
    title: Optional[str] = None,
    creator: Optional[str] = None,
    description: Optional[str] = None,
    plate_names: Optional[dict[int, str]] = None,
    existing_plate_names: Optional[dict[int, str]] = None,
    preserve_existing_metadata: bool = False,
):
    """
    Write rotation features to a GROT format file.

    Args:
        rotation_features: FeatureCollection containing rotation features
        output_path: Path to output .grot file
        title: Optional title for the rotation file
        creator: Optional creator/author name
        description: Optional description
        plate_names: Optional dictionary mapping plate IDs to plate names for new plates
        existing_plate_names: Optional dictionary of plate names from existing file (for append mode)
        preserve_existing_metadata: If True and file exists, preserve existing title/creator/description
    """
    lines = []

    # If preserving metadata, read existing file metadata
    existing_title = None
    existing_creator = None
    existing_description = None

    if preserve_existing_metadata and path.exists(output_path):
        try:
            with open(output_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('@DC:title'):
                        parts = line.split('"')
                        if len(parts) >= 2:
                            existing_title = parts[1]
                    elif line.startswith('@DC:creator:name'):
                        parts = line.split('"')
                        if len(parts) >= 2:
                            existing_creator = parts[1]
                    elif line.startswith('@DC:description'):
                        parts = line.split('"')
                        if len(parts) >= 2:
                            existing_description = parts[1]
        except Exception:
            pass  # If we can't read metadata, just use provided values

    # Use existing metadata if preserving, otherwise use provided values
    final_title = existing_title if preserve_existing_metadata and existing_title else title
    final_creator = existing_creator if preserve_existing_metadata and existing_creator else creator
    final_description = existing_description if preserve_existing_metadata and existing_description else description

    # File header with metadata
    lines.append('''# GROT file generated by GPlates Utilities
# ----------------------------------------------------------------
# --- ROTATION FILE HEADER -----------------------------------
# ----------------------------------------------------------------
@GPLATESROTATIONFILE:version"1.0"
@GPLATESROTATIONFILE:documentation"https://www.earthbyte.org/Resources/Standardfileformats/CHHEI_RotFileStd.pdf"
@FileType"GROT"
@FileVersion"1.0"
#
# ---- FILE METADATA ----------------------------------------------------
#
@DC:namespace"http://purl.org/dc/elements/1.1/"''')

    if final_title:
        lines.append(f'@DC:title"{final_title}"')
    if final_creator:
        lines.append(f'@DC:creator:name"{final_creator}"')

    lines.append(f'@DC:date:created"{datetime.now().isoformat()}"')

    if final_description:
        lines.append(f'@DC:description"{final_description}"')

    lines.append('''# ----------------------------------------------------------------
# --- END ROTATION FILE HEADER -----------------------------------
# ----------------------------------------------------------------''')  # Empty comment line for spacing

    # Merge existing plate names with new ones (new ones take precedence)
    all_plate_names = {}
    if existing_plate_names:
        all_plate_names.update(existing_plate_names)
    if plate_names:
        all_plate_names.update(plate_names)

    # Group rotations by moving plate ID
    rotation_dict = {}  # plate_id -> list of (feature, fixed_id, samples)
    feature_count = 0
    skipped_count = 0

    for feature in rotation_features:
        try:
            fixed_id, moving_id, samples = feature.get_total_reconstruction_pole()
            samples_list = list(samples)  # Convert to list to preserve samples
            logger.info(f"write_grot_file: Feature moving_id={moving_id}, fixed_id={fixed_id}, num_samples={len(samples_list)}")

            if moving_id not in rotation_dict:
                rotation_dict[moving_id] = []

            rotation_dict[moving_id].append((feature, fixed_id, samples_list))
            feature_count += 1
        except (ValueError, AttributeError) as e:
            # Skip features that can't be read as rotation poles
            logger.warning(f"write_grot_file: Skipping feature that can't be read as rotation pole: {e}")
            skipped_count += 1
            continue

    logger.info(f"write_grot_file: Grouped {feature_count} features, skipped {skipped_count}")

    # Write each Moving Plate Rotation Sequence (MPRS)
    for moving_id in sorted(rotation_dict.keys()):
        # Get plate name
        plate_name = all_plate_names.get(moving_id, f"Plate{moving_id}")

        # Create comment with plate name
        lines.append(f"# Moving Plate Rotation Sequence for plate {moving_id} ({plate_name})")

        # Mandatory MPRS metadata
        lines.append(f'> @MPRS:pid"{moving_id}"')
        lines.append(f'> @MPRS:name"{plate_name}"')
        

        # Get the fixed plate ID from the first rotation
        fixed_id = rotation_dict[moving_id][0][1]
        lines.append(f'> @MPRS:ref:fixed"{fixed_id}"')

        # Write all rotations for this moving plate
        for feature, fixed_id, samples in rotation_dict[moving_id]:
            # Sort samples by time (earliest to latest)
            sorted_samples = sorted(samples, key=lambda s: s.get_time())

            for sample in sorted_samples:
                time = sample.get_time()
                rotation = sample.get_value().get_finite_rotation()

                # Extract rotation parameters
                # For identity rotations, use default values
                if rotation.represents_identity_rotation():
                    lat = 0.0
                    lon = 0.0
                    angle = 0.0
                else:
                    # get_euler_pole_and_angle() returns (PointOnSphere, angle)
                    pole_point, angle = rotation.get_euler_pole_and_angle()
                    lat = pole_point.to_lat_lon()[0]
                    lon = pole_point.to_lat_lon()[1]

                # Write rotation line in GROT format
                # Format: MovingID  Time(Ma)  Lat  Lon  Angle  FixedID
                lines.append(
                    f"{moving_id}  {time:.6f}  {lat:.6f}  {lon:.6f}  {angle:.6f}  {fixed_id}"
                )

    # Write to file
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def read_grot_file(input_path: str) -> tuple[FeatureCollection, dict[int, str]]:
    """
    Read a GROT format rotation file and convert to PyGPlates FeatureCollection.

    Args:
        input_path: Path to input .grot file

    Returns:
        Tuple of (FeatureCollection containing the rotation features, dict of plate names)
    """
    rotation_features = []
    plate_names = {}
    current_mprs = None
    current_fixed_id = 0

    try:
        with open(input_path, "r", encoding="utf-8") as f:
            line_num = 0
            for line in f:
                line_num += 1
                line = line.strip()

                # Skip empty lines and comments
                if not line or line.startswith("#"):
                    continue

                # Parse MPRS attributes
                if line.startswith("> @MPRS:pid"):
                    # Extract plate ID from @MPRS:pid"123"
                    try:
                        parts = line.split('"')
                        if len(parts) >= 2:
                            current_mprs = int(parts[1])
                    except (ValueError, IndexError) as e:
                        logger.warning(f"Could not parse MPRS:pid on line {line_num}: {line}")
                    continue

                if line.startswith("> @MPRS:name"):
                    # Extract plate name from @MPRS:name"South America"
                    if current_mprs is not None:
                        try:
                            parts = line.split('"')
                            if len(parts) >= 2:
                                plate_name = parts[1]
                                plate_names[current_mprs] = plate_name
                        except (ValueError, IndexError) as e:
                            logger.warning(f"Could not parse MPRS:name on line {line_num}: {line}")
                    continue

                if line.startswith("> @MPRS:ref:fixed"):
                    # Extract fixed plate ID
                    try:
                        parts = line.split('"')
                        if len(parts) >= 2:
                            current_fixed_id = int(parts[1])
                    except (ValueError, IndexError) as e:
                        logger.warning(f"Could not parse MPRS:ref:fixed on line {line_num}: {line}")
                    continue

                # Skip other > @ attributes and regular @ attributes
                if line.startswith(">") or line.startswith("@"):
                    continue

                # Parse rotation line
                # Format: MovingID  Time(Ma)  Lat  Lon  Angle  FixedID
                parts = line.split()
                if len(parts) >= 6:
                    try:
                        moving_id = int(parts[0])
                        time = float(parts[1])
                        lat = float(parts[2])
                        lon = float(parts[3])
                        angle = float(parts[4])
                        fixed_id = int(parts[5])

                        # Create finite rotation
                        # For identity rotations (angle = 0), use identity rotation
                        if abs(angle) < 1e-10:  # Essentially zero
                            finite_rotation = FiniteRotation.create_identity_rotation()
                        else:
                            # Create axis as PointOnSphere from lat/lon
                            axis = PointOnSphere(lat, lon)
                            finite_rotation = FiniteRotation(axis, angle)

                        # Store rotation data (will be grouped later)
                        rotation_features.append(
                            {
                                "moving_id": moving_id,
                                "fixed_id": fixed_id,
                                "time": time,
                                "rotation": finite_rotation,
                            }
                        )
                    except (ValueError, IndexError) as e:
                        logger.warning(f"Could not parse rotation line {line_num}: {line} - {e}")
                        continue
    except Exception as e:
        raise Exception(f"Error reading GROT file '{input_path}': {str(e)}")

    # Group rotations by moving plate and create features
    rotation_dict = {}  # (moving_id, fixed_id) -> list of (time, rotation)

    for rot in rotation_features:
        key = (rot["moving_id"], rot["fixed_id"])
        if key not in rotation_dict:
            rotation_dict[key] = []
        rotation_dict[key].append((rot["time"], rot["rotation"]))

    # Create FeatureCollection
    fc = FeatureCollection()

    for (moving_id, fixed_id), rotations in rotation_dict.items():
        # Sort by time
        rotations.sort(key=lambda x: x[0])

        # Create time samples
        samples = [
            GpmlTimeSample(GpmlFiniteRotation(rotation), time)
            for time, rotation in rotations
        ]

        # Create feature
        feature = Feature.create_total_reconstruction_sequence(
            fixed_id, moving_id, GpmlIrregularSampling(samples)
        )

        fc.add(feature)

    return fc, plate_names
