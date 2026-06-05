from __future__ import print_function

import math


NAME = "3D-printed Metric Threads V3"
UNIT = "mm"
ANGLE_DEGREES = 60.0
DEFAULT_SIZES = list(range(8, 51))
DEFAULT_PITCHES = [3.5, 5.0]
DEFAULT_OFFSETS = [0.0, 0.1, 0.2, 0.4, 0.8]
MINIMUM_THREAD_DIAMETER = 0.001


def designator(value):
    if int(value) == value:
        return str(int(value))
    return str(value)


def class_label(offset):
    text = ("%.4f" % float(offset)).rstrip("0").rstrip(".")
    if text == "0":
        return "O.0"
    if text.startswith("0."):
        return "O.%s" % text[2:]
    return "O.%s" % text


def basic_thread_height(pitch, angle_degrees=ANGLE_DEGREES):
    return (float(pitch) / 2.0) / math.tan(math.radians(float(angle_degrees) / 2.0))


def basic_thread_diameters(nominal_diameter, pitch, angle_degrees=ANGLE_DEGREES):
    nominal_diameter = float(nominal_diameter)
    pitch = float(pitch)
    h = basic_thread_height(pitch, angle_degrees)
    pitch_diameter = nominal_diameter - 2.0 * (3.0 * h / 8.0)
    minor_diameter = nominal_diameter - 2.0 * (5.0 * h / 8.0)
    return nominal_diameter, pitch_diameter, minor_diameter


def max_external_thread_offset(nominal_diameter, pitch, angle_degrees=ANGLE_DEGREES):
    major, pitch_diameter, minor = basic_thread_diameters(nominal_diameter, pitch, angle_degrees)
    return min(major, pitch_diameter, minor) - MINIMUM_THREAD_DIAMETER


def _validate_thread_dimension_order(major_diameter, pitch_diameter, minor_diameter, gender):
    if not major_diameter > pitch_diameter > minor_diameter > MINIMUM_THREAD_DIAMETER:
        raise ValueError(
            "%s thread dimensions must satisfy major > pitch > minor > 0 after offset"
            % gender
        )


class ThreadDimensions(object):
    def __init__(
        self,
        nominal_diameter,
        pitch,
        offset,
        gender,
        major_diameter,
        pitch_diameter,
        minor_diameter,
        tap_drill=None,
        angle_degrees=ANGLE_DEGREES,
    ):
        self.nominal_diameter = float(nominal_diameter)
        self.pitch = float(pitch)
        self.offset = float(offset)
        self.gender = gender
        self.major_diameter = float(major_diameter)
        self.pitch_diameter = float(pitch_diameter)
        self.minor_diameter = float(minor_diameter)
        self.tap_drill = None if tap_drill is None else float(tap_drill)
        self.angle_degrees = float(angle_degrees)

    @property
    def designation(self):
        return "M%sx%s" % (designator(self.nominal_diameter), designator(self.pitch))

    @property
    def thread_class(self):
        return class_label(self.offset)

    @property
    def major_radius(self):
        return self.major_diameter / 2.0

    @property
    def pitch_radius(self):
        return self.pitch_diameter / 2.0

    @property
    def minor_radius(self):
        return self.minor_diameter / 2.0

    def as_dict(self):
        return {
            "designation": self.designation,
            "gender": self.gender,
            "class": self.thread_class,
            "major_diameter": self.major_diameter,
            "pitch_diameter": self.pitch_diameter,
            "minor_diameter": self.minor_diameter,
            "tap_drill": self.tap_drill,
        }


def thread_dimensions(nominal_diameter, pitch, offset=0.2, gender="external", angle_degrees=ANGLE_DEGREES):
    """Return the same basic dimensions as the upstream Fusion thread XML."""
    gender = gender.lower()
    if gender not in ("external", "internal"):
        raise ValueError("gender must be 'external' or 'internal'")

    nominal_diameter = float(nominal_diameter)
    pitch = float(pitch)
    offset = float(offset)
    if nominal_diameter <= 0:
        raise ValueError("nominal_diameter must be positive")
    if pitch <= 0:
        raise ValueError("pitch must be positive")
    if offset < 0:
        raise ValueError("offset must be zero or positive")

    basic_major_diameter, basic_pitch_diameter, basic_minor_diameter = basic_thread_diameters(
        nominal_diameter,
        pitch,
        angle_degrees,
    )

    if basic_minor_diameter <= 0:
        raise ValueError("pitch is too coarse for the requested nominal diameter")

    if gender == "external":
        if offset > max_external_thread_offset(nominal_diameter, pitch, angle_degrees):
            raise ValueError("offset is too large for the requested external thread")
        major_diameter = basic_major_diameter - offset
        pitch_dia = basic_pitch_diameter - offset
        minor_diameter = basic_minor_diameter - offset
        _validate_thread_dimension_order(major_diameter, pitch_dia, minor_diameter, gender)
        return ThreadDimensions(
            nominal_diameter,
            pitch,
            offset,
            gender,
            major_diameter,
            pitch_dia,
            minor_diameter,
            None,
            angle_degrees,
        )

    tap_drill = nominal_diameter - pitch
    if tap_drill <= MINIMUM_THREAD_DIAMETER:
        raise ValueError("tap drill diameter must be positive for internal threads")
    major_diameter = basic_major_diameter + offset
    pitch_dia = basic_pitch_diameter + offset
    minor_diameter = basic_minor_diameter + offset
    _validate_thread_dimension_order(major_diameter, pitch_dia, minor_diameter, gender)
    return ThreadDimensions(
        nominal_diameter,
        pitch,
        offset,
        gender,
        major_diameter,
        pitch_dia,
        minor_diameter,
        tap_drill,
        angle_degrees,
    )


def _centered_phase(phase, pitch):
    return ((phase + pitch / 2.0) % pitch) - pitch / 2.0


def radius_at_phase(dimensions, phase):
    """Radius for the printable 60-degree flattened thread profile.

    The crest flat is P/8 wide and the root flat is P/4 wide. These
    truncations match the major, pitch, and minor diameter formulas used by
    the upstream Fusion XML generator.
    """
    pitch = dimensions.pitch
    major_radius = dimensions.major_radius
    minor_radius = dimensions.minor_radius

    crest_half_width = pitch / 16.0
    root_start = 3.0 * pitch / 8.0
    flank_width = root_start - crest_half_width
    x = abs(_centered_phase(float(phase), pitch))

    if x <= crest_half_width:
        return major_radius
    if x >= root_start:
        return minor_radius

    t = (x - crest_half_width) / flank_width
    return major_radius + t * (minor_radius - major_radius)


def surface_profile_points(dimensions):
    """Return one pitch of the thread surface as axial/radius points."""
    p = dimensions.pitch
    major = dimensions.major_radius
    minor = dimensions.minor_radius
    return [
        (-p / 2.0, minor),
        (-3.0 * p / 8.0, minor),
        (-p / 16.0, major),
        (p / 16.0, major),
        (3.0 * p / 8.0, minor),
        (p / 2.0, minor),
    ]


def tooth_profile_polygon(dimensions):
    """Return a closed tooth polygon in axial/radius coordinates."""
    p = dimensions.pitch
    major = dimensions.major_radius
    minor = dimensions.minor_radius
    return [
        (-3.0 * p / 8.0, minor),
        (-p / 16.0, major),
        (p / 16.0, major),
        (3.0 * p / 8.0, minor),
        (-3.0 * p / 8.0, minor),
    ]


class MeshData(object):
    def __init__(self, name, vertices=None, faces=None):
        self.name = name
        self.vertices = list(vertices or [])
        self.faces = list(faces or [])

    def add_mesh(self, other):
        offset = len(self.vertices)
        self.vertices.extend(other.vertices)
        for face in other.faces:
            self.faces.append(tuple(index + offset for index in face))

    def translated(self, dx=0.0, dy=0.0, dz=0.0, name=None):
        return MeshData(
            name or self.name,
            [(x + dx, y + dy, z + dz) for x, y, z in self.vertices],
            list(self.faces),
        )


def _hand_sign(hand):
    text = str(hand).lower()
    if text in ("right", "rh", "r"):
        return 1.0
    if text in ("left", "lh", "l"):
        return -1.0
    raise ValueError("hand must be 'right' or 'left'")


def thread_mesh(
    dimensions,
    length,
    radial_segments=96,
    axial_segments_per_pitch=48,
    z_min=0.0,
    phase_offset=0.0,
    hand="right",
    origin=(0.0, 0.0, 0.0),
    name=None,
):
    """Build a closed mesh for an external thread or an internal thread cutter.

    For internal use, subtract this mesh from a nut/body blank. Its outer
    surface is the desired internal-thread void surface, and its center is
    filled so a Boolean difference also cuts the through-hole.
    """
    length = float(length)
    radial_segments = int(radial_segments)
    axial_segments_per_pitch = int(axial_segments_per_pitch)
    if length <= 0:
        raise ValueError("length must be positive")
    if radial_segments < 12:
        raise ValueError("radial_segments must be at least 12")
    if axial_segments_per_pitch < 8:
        raise ValueError("axial_segments_per_pitch must be at least 8")

    turns = length / dimensions.pitch
    z_segments = max(1, int(math.ceil(turns * axial_segments_per_pitch)))
    sign = _hand_sign(hand)
    ox, oy, oz = origin
    vertices = []
    faces = []
    rings = []

    for j in range(z_segments + 1):
        local_z = length * float(j) / float(z_segments)
        actual_z = float(z_min) + local_z
        ring = []
        for i in range(radial_segments):
            theta = 2.0 * math.pi * float(i) / float(radial_segments)
            phase = actual_z - sign * dimensions.pitch * theta / (2.0 * math.pi) - phase_offset
            radius = radius_at_phase(dimensions, phase)
            vertices.append((ox + radius * math.cos(theta), oy + radius * math.sin(theta), oz + actual_z))
            ring.append(len(vertices) - 1)
        rings.append(ring)

    for j in range(z_segments):
        for i in range(radial_segments):
            ni = (i + 1) % radial_segments
            faces.append((rings[j][i], rings[j][ni], rings[j + 1][ni], rings[j + 1][i]))

    start_center = len(vertices)
    vertices.append((ox, oy, oz + float(z_min)))
    end_center = len(vertices)
    vertices.append((ox, oy, oz + float(z_min) + length))

    for i in range(radial_segments):
        ni = (i + 1) % radial_segments
        faces.append((start_center, rings[0][ni], rings[0][i]))
        faces.append((end_center, rings[-1][i], rings[-1][ni]))

    mesh_name = name or "%s_%s_%s" % (dimensions.designation, dimensions.gender, dimensions.thread_class)
    return MeshData(mesh_name, vertices, faces)


def hex_prism_mesh(length, across_flats, z_min=0.0, origin=(0.0, 0.0, 0.0), name="hex_nut_blank"):
    length = float(length)
    across_flats = float(across_flats)
    if length <= 0:
        raise ValueError("length must be positive")
    if across_flats <= 0:
        raise ValueError("across_flats must be positive")

    ox, oy, oz = origin
    circumradius = across_flats / math.sqrt(3.0)
    bottom = []
    top = []
    vertices = []
    for z in (float(z_min), float(z_min) + length):
        for i in range(6):
            theta = math.pi / 6.0 + 2.0 * math.pi * float(i) / 6.0
            vertices.append((ox + circumradius * math.cos(theta), oy + circumradius * math.sin(theta), oz + z))
            if z == float(z_min):
                bottom.append(len(vertices) - 1)
            else:
                top.append(len(vertices) - 1)

    faces = []
    for i in range(6):
        ni = (i + 1) % 6
        faces.append((bottom[i], bottom[ni], top[ni], top[i]))

    bottom_center = len(vertices)
    vertices.append((ox, oy, oz + float(z_min)))
    top_center = len(vertices)
    vertices.append((ox, oy, oz + float(z_min) + length))
    for i in range(6):
        ni = (i + 1) % 6
        faces.append((bottom_center, bottom[ni], bottom[i]))
        faces.append((top_center, top[i], top[ni]))

    return MeshData(name, vertices, faces)


def _hex_ring_vertices(across_flats, z, origin):
    ox, oy, oz = origin
    circumradius = float(across_flats) / math.sqrt(3.0)
    vertices = []
    for i in range(6):
        theta = math.pi / 6.0 + 2.0 * math.pi * float(i) / 6.0
        vertices.append((ox + circumradius * math.cos(theta), oy + circumradius * math.sin(theta), oz + z))
    return vertices


def chamfered_hex_prism_mesh(
    length,
    across_flats,
    chamfer=1.0,
    z_min=0.0,
    origin=(0.0, 0.0, 0.0),
    name="chamfered_hex_nut_blank",
):
    length = float(length)
    across_flats = float(across_flats)
    chamfer = float(chamfer)
    if length <= 0:
        raise ValueError("length must be positive")
    if across_flats <= 0:
        raise ValueError("across_flats must be positive")
    if chamfer <= 0:
        return hex_prism_mesh(length, across_flats, z_min, origin, name)
    if chamfer * 2.0 >= length:
        raise ValueError("chamfer must be less than half the nut length")

    end_across_flats = across_flats - 2.0 * chamfer
    if end_across_flats <= 0:
        raise ValueError("chamfer is too large for the across-flats size")

    z0 = float(z_min)
    ring_specs = [
        (end_across_flats, z0),
        (across_flats, z0 + chamfer),
        (across_flats, z0 + length - chamfer),
        (end_across_flats, z0 + length),
    ]

    vertices = []
    rings = []
    for ring_across_flats, z in ring_specs:
        ring = []
        for vertex in _hex_ring_vertices(ring_across_flats, z, origin):
            vertices.append(vertex)
            ring.append(len(vertices) - 1)
        rings.append(ring)

    faces = []
    for ring_index in range(len(rings) - 1):
        lower = rings[ring_index]
        upper = rings[ring_index + 1]
        for i in range(6):
            ni = (i + 1) % 6
            faces.append((lower[i], lower[ni], upper[ni], upper[i]))

    ox, oy, oz = origin
    bottom_center = len(vertices)
    vertices.append((ox, oy, oz + z0))
    top_center = len(vertices)
    vertices.append((ox, oy, oz + z0 + length))
    for i in range(6):
        ni = (i + 1) % 6
        faces.append((bottom_center, rings[0][ni], rings[0][i]))
        faces.append((top_center, rings[-1][i], rings[-1][ni]))

    return MeshData(name, vertices, faces)


def circular_frustum_mesh(
    length,
    start_radius,
    end_radius,
    radial_segments=96,
    z_min=0.0,
    origin=(0.0, 0.0, 0.0),
    name="frustum_cutter",
):
    length = float(length)
    start_radius = float(start_radius)
    end_radius = float(end_radius)
    radial_segments = int(radial_segments)
    if length <= 0:
        raise ValueError("length must be positive")
    if start_radius <= 0 or end_radius <= 0:
        raise ValueError("radii must be positive")
    if radial_segments < 12:
        raise ValueError("radial_segments must be at least 12")

    ox, oy, oz = origin
    z0 = float(z_min)
    vertices = []
    rings = []
    for radius, z in ((start_radius, z0), (end_radius, z0 + length)):
        ring = []
        for i in range(radial_segments):
            theta = 2.0 * math.pi * float(i) / float(radial_segments)
            vertices.append((ox + radius * math.cos(theta), oy + radius * math.sin(theta), oz + z))
            ring.append(len(vertices) - 1)
        rings.append(ring)

    faces = []
    for i in range(radial_segments):
        ni = (i + 1) % radial_segments
        faces.append((rings[0][i], rings[0][ni], rings[1][ni], rings[1][i]))

    start_center = len(vertices)
    vertices.append((ox, oy, oz + z0))
    end_center = len(vertices)
    vertices.append((ox, oy, oz + z0 + length))
    for i in range(radial_segments):
        ni = (i + 1) % radial_segments
        faces.append((start_center, rings[0][ni], rings[0][i]))
        faces.append((end_center, rings[1][i], rings[1][ni]))

    return MeshData(name, vertices, faces)


def _hex_radius_at_angle(across_flats, theta):
    apothem = float(across_flats) / 2.0
    sector = round(float(theta) / (math.pi / 3.0))
    normal_angle = sector * math.pi / 3.0
    delta = ((float(theta) - normal_angle + math.pi / 6.0) % (math.pi / 3.0)) - math.pi / 6.0
    return apothem / math.cos(delta)


def _sampled_hex_ring(across_flats, z, radial_segments, origin):
    ox, oy, oz = origin
    ring = []
    for i in range(radial_segments):
        theta = 2.0 * math.pi * float(i) / float(radial_segments)
        radius = _hex_radius_at_angle(across_flats, theta)
        ring.append((ox + radius * math.cos(theta), oy + radius * math.sin(theta), oz + z))
    return ring


def threaded_hex_nut_mesh(
    dimensions,
    length,
    across_flats,
    outer_chamfer=1.0,
    entry_chamfer=0.0,
    radial_segments=96,
    axial_segments_per_pitch=48,
    z_min=0.0,
    hand="right",
    origin=(0.0, 0.0, 0.0),
    name=None,
):
    """Build a finished threaded hex nut directly as a closed mesh shell."""
    length = float(length)
    across_flats = float(across_flats)
    outer_chamfer = float(outer_chamfer)
    entry_chamfer = float(entry_chamfer)
    radial_segments = int(radial_segments)
    axial_segments_per_pitch = int(axial_segments_per_pitch)
    if dimensions.gender != "internal":
        raise ValueError("threaded_hex_nut_mesh requires internal thread dimensions")
    if length <= 0:
        raise ValueError("length must be positive")
    if across_flats <= dimensions.major_diameter:
        raise ValueError("across_flats must be larger than the thread major diameter")
    if outer_chamfer < 0 or entry_chamfer < 0:
        raise ValueError("chamfers must be zero or positive")
    if radial_segments < 12:
        raise ValueError("radial_segments must be at least 12")
    if axial_segments_per_pitch < 8:
        raise ValueError("axial_segments_per_pitch must be at least 8")

    if outer_chamfer * 2.0 >= length:
        outer_chamfer = 0.0
    end_across_flats = across_flats - 2.0 * outer_chamfer
    if outer_chamfer <= 0 or end_across_flats <= dimensions.major_diameter:
        outer_ring_specs = [(across_flats, float(z_min)), (across_flats, float(z_min) + length)]
    else:
        outer_ring_specs = [
            (end_across_flats, float(z_min)),
            (across_flats, float(z_min) + outer_chamfer),
            (across_flats, float(z_min) + length - outer_chamfer),
            (end_across_flats, float(z_min) + length),
        ]

    max_inner_diameter_at_ends = dimensions.major_diameter + 2.0 * entry_chamfer
    minimum_outer_across_flats = min(ring_across_flats for ring_across_flats, z in outer_ring_specs)
    if max_inner_diameter_at_ends >= minimum_outer_across_flats:
        raise ValueError("entry_chamfer leaves no wall thickness at the nut ends")

    turns = length / dimensions.pitch
    z_segments = max(1, int(math.ceil(turns * axial_segments_per_pitch)))
    sign = _hand_sign(hand)
    ox, oy, oz = origin
    vertices = []
    faces = []
    outer_rings = []

    for ring_across_flats, z in outer_ring_specs:
        ring = []
        for vertex in _sampled_hex_ring(ring_across_flats, z, radial_segments, origin):
            vertices.append(vertex)
            ring.append(len(vertices) - 1)
        outer_rings.append(ring)

    inner_rings = []
    for j in range(z_segments + 1):
        local_z = length * float(j) / float(z_segments)
        actual_z = float(z_min) + local_z
        distance_to_end = min(local_z, length - local_z)
        entry_blend = 0.0
        if entry_chamfer > 0 and distance_to_end < entry_chamfer:
            entry_blend = (entry_chamfer - distance_to_end) / entry_chamfer
        ring = []
        for i in range(radial_segments):
            theta = 2.0 * math.pi * float(i) / float(radial_segments)
            phase = actual_z - sign * dimensions.pitch * theta / (2.0 * math.pi)
            radius = radius_at_phase(dimensions, phase) + entry_blend * entry_chamfer
            vertices.append((ox + radius * math.cos(theta), oy + radius * math.sin(theta), oz + actual_z))
            ring.append(len(vertices) - 1)
        inner_rings.append(ring)

    for ring_index in range(len(outer_rings) - 1):
        lower = outer_rings[ring_index]
        upper = outer_rings[ring_index + 1]
        for i in range(radial_segments):
            ni = (i + 1) % radial_segments
            faces.append((lower[i], lower[ni], upper[ni], upper[i]))

    for ring_index in range(len(inner_rings) - 1):
        lower = inner_rings[ring_index]
        upper = inner_rings[ring_index + 1]
        for i in range(radial_segments):
            ni = (i + 1) % radial_segments
            faces.append((lower[i], upper[i], upper[ni], lower[ni]))

    bottom_outer = outer_rings[0]
    top_outer = outer_rings[-1]
    bottom_inner = inner_rings[0]
    top_inner = inner_rings[-1]
    for i in range(radial_segments):
        ni = (i + 1) % radial_segments
        faces.append((bottom_outer[i], bottom_inner[i], bottom_inner[ni], bottom_outer[ni]))
        faces.append((top_outer[i], top_outer[ni], top_inner[ni], top_inner[i]))

    mesh_name = name or "%s_%s_threaded_hex_nut" % (dimensions.designation, dimensions.thread_class)
    return MeshData(mesh_name, vertices, faces)


def threaded_hex_bolt_mesh(
    dimensions,
    thread_length,
    head_length,
    head_across_flats,
    head_chamfer=1.0,
    radial_segments=96,
    axial_segments_per_pitch=48,
    z_min=0.0,
    hand="right",
    origin=(0.0, 0.0, 0.0),
    name=None,
):
    """Build a finished external threaded bolt with a chamfered hex head."""
    thread_length = float(thread_length)
    head_length = float(head_length)
    head_across_flats = float(head_across_flats)
    head_chamfer = float(head_chamfer)
    radial_segments = int(radial_segments)
    axial_segments_per_pitch = int(axial_segments_per_pitch)
    if dimensions.gender != "external":
        raise ValueError("threaded_hex_bolt_mesh requires external thread dimensions")
    if thread_length <= 0:
        raise ValueError("thread_length must be positive")
    if head_length <= 0:
        raise ValueError("head_length must be positive")
    if head_across_flats <= dimensions.major_diameter:
        raise ValueError("head_across_flats must be larger than the thread major diameter")
    if head_chamfer < 0:
        raise ValueError("head_chamfer must be zero or positive")
    if radial_segments < 12:
        raise ValueError("radial_segments must be at least 12")
    if axial_segments_per_pitch < 8:
        raise ValueError("axial_segments_per_pitch must be at least 8")

    if head_chamfer * 2.0 >= head_length:
        head_chamfer = 0.0
    end_across_flats = head_across_flats - 2.0 * head_chamfer
    head_z0 = float(z_min) - head_length
    head_z1 = float(z_min)
    if head_chamfer <= 0 or end_across_flats <= dimensions.major_diameter:
        head_ring_specs = [(head_across_flats, head_z0), (head_across_flats, head_z1)]
    else:
        head_ring_specs = [
            (end_across_flats, head_z0),
            (head_across_flats, head_z0 + head_chamfer),
            (head_across_flats, head_z1 - head_chamfer),
            (end_across_flats, head_z1),
        ]

    turns = thread_length / dimensions.pitch
    z_segments = max(1, int(math.ceil(turns * axial_segments_per_pitch)))
    sign = _hand_sign(hand)
    ox, oy, oz = origin
    vertices = []
    faces = []
    head_rings = []

    for ring_across_flats, z in head_ring_specs:
        ring = []
        for vertex in _sampled_hex_ring(ring_across_flats, z, radial_segments, origin):
            vertices.append(vertex)
            ring.append(len(vertices) - 1)
        head_rings.append(ring)

    shaft_rings = []
    for j in range(z_segments + 1):
        local_z = thread_length * float(j) / float(z_segments)
        actual_z = float(z_min) + local_z
        ring = []
        for i in range(radial_segments):
            theta = 2.0 * math.pi * float(i) / float(radial_segments)
            phase = actual_z - sign * dimensions.pitch * theta / (2.0 * math.pi)
            radius = radius_at_phase(dimensions, phase)
            vertices.append((ox + radius * math.cos(theta), oy + radius * math.sin(theta), oz + actual_z))
            ring.append(len(vertices) - 1)
        shaft_rings.append(ring)

    for ring_index in range(len(head_rings) - 1):
        lower = head_rings[ring_index]
        upper = head_rings[ring_index + 1]
        for i in range(radial_segments):
            ni = (i + 1) % radial_segments
            faces.append((lower[i], lower[ni], upper[ni], upper[i]))

    for ring_index in range(len(shaft_rings) - 1):
        lower = shaft_rings[ring_index]
        upper = shaft_rings[ring_index + 1]
        for i in range(radial_segments):
            ni = (i + 1) % radial_segments
            faces.append((lower[i], lower[ni], upper[ni], upper[i]))

    bottom_center = len(vertices)
    vertices.append((ox, oy, oz + head_z0))
    end_center = len(vertices)
    vertices.append((ox, oy, oz + float(z_min) + thread_length))

    bottom_head = head_rings[0]
    top_head = head_rings[-1]
    shaft_base = shaft_rings[0]
    shaft_end = shaft_rings[-1]
    for i in range(radial_segments):
        ni = (i + 1) % radial_segments
        faces.append((bottom_center, bottom_head[ni], bottom_head[i]))
        faces.append((top_head[i], top_head[ni], shaft_base[ni], shaft_base[i]))
        faces.append((end_center, shaft_end[i], shaft_end[ni]))

    mesh_name = name or "%s_%s_threaded_hex_bolt" % (dimensions.designation, dimensions.thread_class)
    return MeshData(mesh_name, vertices, faces)


def hex_bolt_recess_cutter_meshes(
    dimensions,
    thread_length,
    head_length,
    head_across_flats,
    head_chamfer=1.0,
    head_clearance=0.2,
    cutter_overrun=2.0,
    radial_segments=96,
    axial_segments_per_pitch=48,
    z_min=0.0,
    hand="right",
    origin=(0.0, 0.0, 0.0),
    name=None,
):
    """Build separate boolean cutters for a threaded hex-bolt recess.

    The thread cutter uses internal thread dimensions and overlaps the head
    pocket slightly. The head cutter is a simple chamfered hex solid. Keeping
    them separate gives Rhino's mesh booleans fewer coplanar shoulder faces to
    resolve than a finished bolt mesh used as a subtractive cutter.
    """
    thread_length = float(thread_length)
    head_length = float(head_length)
    head_across_flats = float(head_across_flats)
    head_chamfer = float(head_chamfer)
    head_clearance = float(head_clearance)
    cutter_overrun = float(cutter_overrun)
    radial_segments = int(radial_segments)
    axial_segments_per_pitch = int(axial_segments_per_pitch)
    if dimensions.gender != "internal":
        raise ValueError("hex_bolt_recess_cutter_meshes requires internal thread dimensions")
    if thread_length <= 0:
        raise ValueError("thread_length must be positive")
    if head_length <= 0:
        raise ValueError("head_length must be positive")
    if head_across_flats <= dimensions.major_diameter:
        raise ValueError("head_across_flats must be larger than the thread major diameter")
    if head_chamfer < 0 or head_clearance < 0 or cutter_overrun < 0:
        raise ValueError("head_chamfer, head_clearance, and cutter_overrun must be zero or positive")
    if radial_segments < 12:
        raise ValueError("radial_segments must be at least 12")
    if axial_segments_per_pitch < 8:
        raise ValueError("axial_segments_per_pitch must be at least 8")

    base_name = name or "%s_%s_hex_bolt_recess" % (dimensions.designation, dimensions.thread_class)
    thread_cutter = thread_mesh(
        dimensions,
        thread_length + 2.0 * cutter_overrun,
        radial_segments=radial_segments,
        axial_segments_per_pitch=axial_segments_per_pitch,
        z_min=float(z_min) - cutter_overrun,
        hand=hand,
        origin=origin,
        name="%s_thread_cutter" % base_name,
    )

    head_cutter_length = head_length + cutter_overrun
    head_cutter_across_flats = head_across_flats + 2.0 * head_clearance
    if head_chamfer * 2.0 >= head_cutter_length:
        head_chamfer = 0.0
    if head_cutter_across_flats - 2.0 * head_chamfer <= 0:
        head_chamfer = 0.0
    head_cutter = chamfered_hex_prism_mesh(
        head_cutter_length,
        head_cutter_across_flats,
        chamfer=head_chamfer,
        z_min=float(z_min) - head_length - cutter_overrun,
        origin=origin,
        name="%s_head_cutter" % base_name,
    )

    return {
        "thread_cutter": thread_cutter,
        "head_cutter": head_cutter,
    }


def coupling_pair_meshes(
    nominal_diameter=20.0,
    pitch=3.5,
    offset=0.2,
    rod_length=18.0,
    gap=1.0,
    nut_length=None,
    across_flats=None,
    radial_segments=96,
    axial_segments_per_pitch=48,
    hand="right",
):
    """Return two threaded external halves, a hex blank, and a nut cutter."""
    rod_length = float(rod_length)
    gap = float(gap)
    if nut_length is None:
        nut_length = 2.0 * rod_length + gap
    nut_length = float(nut_length)
    if across_flats is None:
        across_flats = max(float(nominal_diameter) * 1.8, float(nominal_diameter) + 8.0)

    external = thread_dimensions(nominal_diameter, pitch, offset, "external")
    internal = thread_dimensions(nominal_diameter, pitch, offset, "internal")
    left_z = -gap / 2.0 - rod_length
    right_z = gap / 2.0
    cutter_z = -nut_length / 2.0

    return {
        "left_external_half": thread_mesh(
            external,
            rod_length,
            radial_segments,
            axial_segments_per_pitch,
            z_min=left_z,
            hand=hand,
            name="%s_%s_left_external_half" % (external.designation, external.thread_class),
        ),
        "right_external_half": thread_mesh(
            external,
            rod_length,
            radial_segments,
            axial_segments_per_pitch,
            z_min=right_z,
            hand=hand,
            name="%s_%s_right_external_half" % (external.designation, external.thread_class),
        ),
        "internal_nut_cutter": thread_mesh(
            internal,
            nut_length,
            radial_segments,
            axial_segments_per_pitch,
            z_min=cutter_z,
            hand=hand,
            name="%s_%s_internal_nut_cutter" % (internal.designation, internal.thread_class),
        ),
        "hex_nut_blank": hex_prism_mesh(
            nut_length,
            across_flats,
            z_min=cutter_z,
            name="%s_hex_nut_blank" % external.designation,
        ),
    }


def triangulated_faces(mesh):
    for face in mesh.faces:
        if len(face) == 3:
            yield face
        elif len(face) == 4:
            yield (face[0], face[1], face[2])
            yield (face[0], face[2], face[3])
        else:
            for i in range(1, len(face) - 1):
                yield (face[0], face[i], face[i + 1])


def export_obj(path, meshes):
    if isinstance(meshes, MeshData):
        meshes = [meshes]
    vertex_offset = 0
    with open(path, "w") as handle:
        handle.write("# Printable metric thread meshes, units: mm\n")
        for mesh in meshes:
            handle.write("o %s\n" % mesh.name)
            for x, y, z in mesh.vertices:
                handle.write("v %.9g %.9g %.9g\n" % (x, y, z))
            for face in mesh.faces:
                indices = [str(index + 1 + vertex_offset) for index in face]
                handle.write("f %s\n" % " ".join(indices))
            vertex_offset += len(mesh.vertices)


def _triangle_normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length == 0:
        return (0.0, 0.0, 0.0)
    return (nx / length, ny / length, nz / length)


def export_stl_ascii(path, mesh):
    with open(path, "w") as handle:
        handle.write("solid %s\n" % mesh.name)
        for face in triangulated_faces(mesh):
            a = mesh.vertices[face[0]]
            b = mesh.vertices[face[1]]
            c = mesh.vertices[face[2]]
            normal = _triangle_normal(a, b, c)
            handle.write("  facet normal %.9g %.9g %.9g\n" % normal)
            handle.write("    outer loop\n")
            for vertex in (a, b, c):
                handle.write("      vertex %.9g %.9g %.9g\n" % vertex)
            handle.write("    endloop\n")
            handle.write("  endfacet\n")
        handle.write("endsolid %s\n" % mesh.name)


def write_profile_csv(path, profiles):
    with open(path, "w") as handle:
        handle.write("name,point_index,axial_mm,radius_mm\n")
        for name, points in profiles:
            for index, (axial, radius) in enumerate(points):
                handle.write("%s,%d,%.9g,%.9g\n" % (name, index, axial, radius))


def write_profile_dxf(path, profiles):
    with open(path, "w") as handle:
        handle.write("0\nSECTION\n2\nENTITIES\n")
        for name, points in profiles:
            closed = 1 if points and points[0] == points[-1] else 0
            handle.write("0\nLWPOLYLINE\n8\n%s\n90\n%d\n70\n%d\n" % (name, len(points), closed))
            for axial, radius in points:
                handle.write("10\n%.9g\n20\n%.9g\n" % (axial, radius))
        handle.write("0\nENDSEC\n0\nEOF\n")


def mesh_edge_counts(mesh):
    counts = {}
    for face in mesh.faces:
        for i in range(len(face)):
            edge = tuple(sorted((face[i], face[(i + 1) % len(face)])))
            counts[edge] = counts.get(edge, 0) + 1
    boundary = sum(1 for value in counts.values() if value == 1)
    nonmanifold = sum(1 for value in counts.values() if value > 2)
    return boundary, nonmanifold
