"""
GROT File Manager

Centralized module for reading and writing GPlates rotation files (.grot format).
This handles all .grot file operations to ensure consistent formatting across the application.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import re
from os import path

# Enable debug logging
DEBUG = True


def _log(message: str) -> None:
    """Print debug message if DEBUG is enabled."""
    if DEBUG:
        print(f"[GROT] {message}")


@dataclass
class RotationPole:
    """A single rotation pole entry."""

    plate_id: int
    time: float
    lat: float
    lon: float
    angle: float
    fixed_plate_id: int


@dataclass
class MovingPlateRotationSequence:
    """An MPRS block - all rotations for one moving plate."""

    plate_id: int
    name: str
    fixed_ref: Optional[int] = None
    rotations: list[RotationPole] = field(default_factory=list)

    def add_rotation(self, rotation: RotationPole) -> None:
        """Add a rotation pole, maintaining time order."""
        self.rotations.append(rotation)
        self.rotations.sort(key=lambda r: r.time)

    def get_rotation_at_time(self, time: float) -> Optional[RotationPole]:
        """Get rotation at specific time."""
        for rotation in self.rotations:
            if abs(rotation.time - time) < 0.0001:
                return rotation
        return None

    def remove_rotation_at_time(self, time: float) -> bool:
        """Remove rotation at specific time. Returns True if found and removed."""
        for i, rotation in enumerate(self.rotations):
            if abs(rotation.time - time) < 0.0001:
                del self.rotations[i]
                return True
        return False


@dataclass
class GrotFile:
    """Complete .grot file representation."""

    title: str
    description: str
    created: datetime
    sequences: dict[int, MovingPlateRotationSequence] = field(default_factory=dict)

    def add_sequence(self, sequence: MovingPlateRotationSequence) -> None:
        """Add or replace a sequence."""
        self.sequences[sequence.plate_id] = sequence

    def get_sequence(self, plate_id: int) -> Optional[MovingPlateRotationSequence]:
        """Get sequence by plate ID."""
        return self.sequences.get(plate_id)

    def remove_sequence(self, plate_id: int) -> bool:
        """Remove sequence by plate ID. Returns True if found and removed."""
        if plate_id in self.sequences:
            del self.sequences[plate_id]
            return True
        return False


# --- File Reading ---


def read_grot_file(file_path: str) -> GrotFile:
    """Read a .grot file and return a GrotFile object."""
    title = ""
    description = ""
    created = datetime.now()
    sequences: dict[int, MovingPlateRotationSequence] = {}

    current_mprs: Optional[MovingPlateRotationSequence] = None

    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            # Skip empty lines and comment-only lines
            if not line or (line.startswith("#") and not line.startswith("> ")):
                continue

            # Parse header metadata
            if line.startswith("@DC:title"):
                match = re.search(r'@DC:title"([^"]*)"', line)
                if match:
                    title = match.group(1)
                continue

            if line.startswith("@DC:description"):
                match = re.search(r'@DC:description"([^"]*)"', line)
                if match:
                    description = match.group(1)
                continue

            if line.startswith("@DC:date:created"):
                match = re.search(r'@DC:date:created"([^"]*)"', line)
                if match:
                    try:
                        created = datetime.fromisoformat(match.group(1))
                    except ValueError:
                        pass
                continue

            # Parse MPRS headers
            if line.startswith("> @MPRS:pid"):
                match = re.search(r'@MPRS:pid"(\d+)"', line)
                if match:
                    plate_id = int(match.group(1))
                    current_mprs = MovingPlateRotationSequence(
                        plate_id=plate_id, name=f"Plate {plate_id}"
                    )
                    sequences[plate_id] = current_mprs
                continue

            if line.startswith("> @MPRS:name") and current_mprs:
                match = re.search(r'@MPRS:name"([^"]*)"', line)
                if match:
                    current_mprs.name = match.group(1)
                continue

            if line.startswith("> @MPRS:ref:fixed") and current_mprs:
                match = re.search(r'@MPRS:ref:fixed"(\d+)"', line)
                if match:
                    current_mprs.fixed_ref = int(match.group(1))
                continue

            # Skip other header/metadata lines
            if line.startswith("@") or line.startswith(">"):
                continue

            # Parse rotation data lines
            # Format: PID TIME LAT LON ANGLE FIXED_PID
            parts = line.split()
            if len(parts) >= 6:
                try:
                    plate_id = int(parts[0])
                    time = float(parts[1])
                    lat = float(parts[2])
                    lon = float(parts[3])
                    angle = float(parts[4])
                    fixed_plate_id = int(parts[5])

                    rotation = RotationPole(
                        plate_id=plate_id,
                        time=time,
                        lat=lat,
                        lon=lon,
                        angle=angle,
                        fixed_plate_id=fixed_plate_id,
                    )

                    # Add to appropriate sequence
                    if plate_id in sequences:
                        sequences[plate_id].rotations.append(rotation)
                    else:
                        # Create new sequence if not exists
                        mprs = MovingPlateRotationSequence(
                            plate_id=plate_id, name=f"Plate {plate_id}"
                        )
                        mprs.rotations.append(rotation)
                        sequences[plate_id] = mprs

                except (ValueError, IndexError):
                    continue

    return GrotFile(
        title=title, description=description, created=created, sequences=sequences
    )


# --- File Writing ---


def _write_header(f, title: str, description: str, created: datetime) -> None:
    """Write the .grot file header."""
    f.write("# GROT file generated by GPlates Utilities\n")
    f.write("# ----------------------------------------------------------------\n")
    f.write("# --- ROTATION FILE HEADER -----------------------------------\n")
    f.write("# ----------------------------------------------------------------\n")
    f.write('@GPLATESROTATIONFILE:version"1.0"\n')
    f.write(
        '@GPLATESROTATIONFILE:documentation"https://www.earthbyte.org/Resources/Standardfileformats/CHHEI_RotFileStd.pdf"\n'
    )
    f.write('@FileType"GROT"\n')
    f.write('@FileVersion"1.0"\n')
    f.write("#\n")
    f.write("# ---- FILE METADATA ----------------------------------------------------\n")
    f.write("#\n")
    f.write('@DC:namespace"http://purl.org/dc/elements/1.1/"\n')
    f.write(f'@DC:title"{title}"\n')
    f.write(f'@DC:date:created"{created.isoformat()}"\n')
    f.write(f'@DC:description"{description}"\n')
    f.write("# ----------------------------------------------------------------\n")
    f.write("# --- END ROTATION FILE HEADER -----------------------------------\n")
    f.write("# ----------------------------------------------------------------\n")


def _write_sequence(f, sequence: MovingPlateRotationSequence) -> None:
    """Write an MPRS block."""
    f.write(f"# Moving Plate Rotation Sequence for plate {sequence.plate_id} ({sequence.name})\n")
    f.write(f'> @MPRS:pid"{sequence.plate_id}"\n')
    f.write(f'> @MPRS:name"{sequence.name}"\n')
    if sequence.fixed_ref is not None:
        f.write(f'> @MPRS:ref:fixed"{sequence.fixed_ref}"\n')

    for rotation in sequence.rotations:
        f.write(
            f"{rotation.plate_id}  {rotation.time:.6f}  {rotation.lat:.6f}  "
            f"{rotation.lon:.6f}  {rotation.angle:.6f}  {rotation.fixed_plate_id}\n"
        )


def write_grot_file(grot: GrotFile, file_path: str) -> None:
    """Write a GrotFile to disk."""
    with open(file_path, "w", encoding="utf-8") as f:
        _write_header(f, grot.title, grot.description, grot.created)

        # Sort sequences by plate ID for consistent output
        for plate_id in sorted(grot.sequences.keys()):
            _write_sequence(f, grot.sequences[plate_id])


def initialize_grot_file(
    file_path: str, title: str, description: str
) -> GrotFile:
    """Create a new empty .grot file with header."""
    grot = GrotFile(title=title, description=description, created=datetime.now())
    write_grot_file(grot, file_path)
    return grot


# --- High-Level Operations ---


def add_rotations_to_file(
    file_path: str,
    rotations: list[RotationPole],
    plate_names: dict[int, str],
    title: str = "Rotation Model",
    description: str = "Generated rotations",
    append: bool = True,
) -> None:
    """
    Add rotations to a .grot file.

    If append=True and file exists, merges with existing data.
    If append=False or file doesn't exist, creates new file.
    """
    _log(f"add_rotations_to_file called:")
    _log(f"  file_path: {file_path}")
    _log(f"  rotations count: {len(rotations)}")
    _log(f"  plate_names: {plate_names}")
    _log(f"  append: {append}")

    # Load existing or create new
    if append and path.exists(file_path):
        _log(f"  Loading existing file for append")
        grot = read_grot_file(file_path)
    else:
        _log(f"  Creating new GrotFile")
        grot = GrotFile(title=title, description=description, created=datetime.now())

    # Group rotations by plate ID
    _log(f"  Processing {len(rotations)} rotations...")
    for i, rotation in enumerate(rotations):
        plate_id = rotation.plate_id
        if plate_id not in grot.sequences:
            name = plate_names.get(plate_id, f"Plate {plate_id}")
            _log(f"    Creating new sequence for plate {plate_id} ({name})")
            grot.sequences[plate_id] = MovingPlateRotationSequence(
                plate_id=plate_id, name=name
            )
        grot.sequences[plate_id].add_rotation(rotation)
        if i < 5:  # Log first 5 rotations
            _log(f"    Added rotation: plate={rotation.plate_id}, time={rotation.time}, lat={rotation.lat}, lon={rotation.lon}, angle={rotation.angle}")

    _log(f"  Total sequences: {len(grot.sequences)}")
    for pid, seq in grot.sequences.items():
        _log(f"    Plate {pid} ({seq.name}): {len(seq.rotations)} rotations")

    write_grot_file(grot, file_path)
    _log(f"  File written successfully")


def replace_sequences_in_file(
    file_path: str,
    rotations: list[RotationPole],
    plate_names: dict[int, str],
    title: str = "Rotation Model",
    description: str = "Updated rotations",
) -> None:
    """
    Replace specific plate sequences in a .grot file while preserving others.

    This function:
    - Reads the existing file (if it exists)
    - Identifies which plates are in the new rotations
    - Completely replaces the sequences for those plates
    - Preserves all other sequences unchanged

    Use this when you need to update specific plates without affecting others.
    """
    _log(f"replace_sequences_in_file called:")
    _log(f"  file_path: {file_path}")
    _log(f"  rotations count: {len(rotations)}")
    _log(f"  plate_names: {plate_names}")

    # Load existing or create new
    if path.exists(file_path):
        _log(f"  Loading existing file")
        grot = read_grot_file(file_path)
    else:
        _log(f"  Creating new GrotFile")
        grot = GrotFile(title=title, description=description, created=datetime.now())

    # Find which plate IDs are being replaced
    plates_to_replace = set(r.plate_id for r in rotations)
    _log(f"  Plates to replace: {plates_to_replace}")

    # Remove existing sequences for plates we're replacing
    for plate_id in plates_to_replace:
        if plate_id in grot.sequences:
            _log(f"    Removing existing sequence for plate {plate_id}")
            del grot.sequences[plate_id]

    # Add the new rotations
    for rotation in rotations:
        plate_id = rotation.plate_id
        if plate_id not in grot.sequences:
            name = plate_names.get(plate_id, f"Plate {plate_id}")
            _log(f"    Creating new sequence for plate {plate_id} ({name})")
            grot.sequences[plate_id] = MovingPlateRotationSequence(
                plate_id=plate_id, name=name
            )
        grot.sequences[plate_id].add_rotation(rotation)

    _log(f"  Total sequences after update: {len(grot.sequences)}")
    for pid, seq in grot.sequences.items():
        _log(f"    Plate {pid} ({seq.name}): {len(seq.rotations)} rotations")

    write_grot_file(grot, file_path)
    _log(f"  File written successfully")


def merge_grot_files(base_path: str, additions_path: str, output_path: str) -> None:
    """Merge two .grot files, with additions overriding base where plate IDs match."""
    base = read_grot_file(base_path)
    additions = read_grot_file(additions_path)

    # Merge sequences
    for plate_id, sequence in additions.sequences.items():
        base.sequences[plate_id] = sequence

    write_grot_file(base, output_path)


# --- Conversion from PyGPlates FeatureCollection ---


def feature_collection_to_rotations(
    fc, plate_names: Optional[dict[int, str]] = None
) -> tuple[list[RotationPole], dict[int, str]]:
    """
    Convert a PyGPlates FeatureCollection of rotation features to RotationPole list.

    PyGPlates TotalReconstructionSequence features have:
    - get_total_reconstruction_pole() returns (fixed_plate_id, moving_plate_id, GpmlIrregularSampling)
    - The GpmlIrregularSampling contains time samples with finite rotations

    Returns:
        Tuple of (list of RotationPoles, dict of plate_id -> plate_name)
    """
    _log(f"feature_collection_to_rotations called:")
    _log(f"  FeatureCollection has {len(fc)} features")
    _log(f"  Input plate_names: {plate_names}")

    rotations = []
    names = plate_names.copy() if plate_names else {}

    for i, feature in enumerate(fc):
        try:
            feature_type = feature.get_feature_type()
            _log(f"  Feature {i}: type={feature_type}")

            # Get the total reconstruction pole - returns tuple: (fixed_plate_id, moving_plate_id, irregular_sampling)
            total_reconstruction_pole = feature.get_total_reconstruction_pole()
            _log(f"    total_reconstruction_pole: {total_reconstruction_pole}")

            if total_reconstruction_pole is None:
                _log(f"    Skipping - no total_reconstruction_pole")
                continue

            # Unpack the tuple: (fixed_plate_id, moving_plate_id, irregular_sampling)
            fixed_plate_id, moving_plate_id, irregular_sampling = total_reconstruction_pole
            _log(f"    fixed_plate_id={fixed_plate_id}, moving_plate_id={moving_plate_id}")

            # Get plate name if available
            if moving_plate_id not in names:
                name = feature.get_name()
                if name:
                    names[moving_plate_id] = name
                    _log(f"    Got name: {name}")

            # Extract time samples from the irregular sampling
            time_samples = list(irregular_sampling.get_enabled_time_samples())
            _log(f"    Time samples count: {len(time_samples)}")

            for time_sample in time_samples:
                # get_time() returns float directly, not a GeoTimeInstant
                time = time_sample.get_time()
                if hasattr(time, 'get_value'):
                    time = time.get_value()

                # get_value() returns the property value (FiniteRotation)
                sample_value = time_sample.get_value()
                if hasattr(sample_value, 'get_finite_rotation'):
                    finite_rotation = sample_value.get_finite_rotation()
                else:
                    # It might already be a FiniteRotation
                    finite_rotation = sample_value

                # Get Euler pole and angle
                pole_lat, pole_lon, angle_degrees = (
                    finite_rotation.get_lat_lon_euler_pole_and_angle_degrees()
                )

                rotation = RotationPole(
                    plate_id=moving_plate_id,
                    time=time,
                    lat=pole_lat,
                    lon=pole_lon,
                    angle=angle_degrees,
                    fixed_plate_id=fixed_plate_id,
                )
                rotations.append(rotation)
                _log(f"      Added: time={time}, lat={pole_lat:.4f}, lon={pole_lon:.4f}, angle={angle_degrees:.4f}, fixed={fixed_plate_id}")

        except Exception as e:
            _log(f"    Exception: {e}")
            import traceback
            traceback.print_exc()
            continue

    _log(f"  Total rotations extracted: {len(rotations)}")
    _log(f"  Final names dict: {names}")
    return rotations, names
