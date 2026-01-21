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
)
from .utils import get_all_reconstruction_plate_ids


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
    Change the fixed/conjugate plate for specified moving plates.

    Args:
        rotations: Rotation feature collection
        moving_plate_ids: List of moving plate IDs to modify
        new_fixed_plate_id: New fixed plate ID (0 for anchor plate)
        start_time: Optional start time filter (oldest time to include)
        end_time: Optional end time filter (youngest time to include)

    Returns:
        Modified FeatureCollection with updated fixed plate references
    """
    fc = FeatureCollection()

    for feature in rotations:
        fixed_id, plate_id, samples = feature.get_total_reconstruction_pole()

        if plate_id in moving_plate_ids:
            # Filter samples by time if specified
            if start_time is not None or end_time is not None:
                filtered_samples = []
                for sample in samples:
                    sample_time = sample.get_time()
                    if start_time is not None and sample_time > start_time:
                        continue
                    if end_time is not None and sample_time < end_time:
                        continue
                    filtered_samples.append(sample)

                if filtered_samples:
                    # Create new feature with updated fixed plate and filtered samples
                    new_feature = Feature.create_total_reconstruction_sequence(
                        new_fixed_plate_id,
                        plate_id,
                        GpmlIrregularSampling(filtered_samples),
                    )
                    fc.add(new_feature)

                    # Also keep samples outside the time range with original fixed plate
                    outside_samples = []
                    for sample in samples:
                        sample_time = sample.get_time()
                        include = False
                        if start_time is not None and sample_time > start_time:
                            include = True
                        if end_time is not None and sample_time < end_time:
                            include = True
                        if include:
                            outside_samples.append(sample)

                    if outside_samples:
                        original_feature = Feature.create_total_reconstruction_sequence(
                            fixed_id,
                            plate_id,
                            GpmlIrregularSampling(outside_samples),
                        )
                        fc.add(original_feature)
            else:
                # Change all samples to new fixed plate
                new_feature = Feature.create_total_reconstruction_sequence(
                    new_fixed_plate_id,
                    plate_id,
                    GpmlIrregularSampling(samples),
                )
                fc.add(new_feature)
        else:
            # Keep feature unchanged
            fc.add(feature.clone())

    return fc
