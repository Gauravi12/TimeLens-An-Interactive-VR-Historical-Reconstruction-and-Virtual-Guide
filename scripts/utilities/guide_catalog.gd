class_name GuideCatalog
extends RefCounted

## Embedded canonical catalog of all 9 Taj Mahal guided tour stops (Godot right-handed Y-up).
## Used immediately at startup and as offline fallback if the Python FastAPI backend is offline.

const MOVE_DURATION := 2.6
const WAIT_AFTER_CLIP := 1.1

static func unity_to_godot(v: Vector3) -> Vector3:
	return Vector3(v.x, v.y, -v.z)

static func get_default_stops() -> Array[Dictionary]:
	return [
		{
			"id": 1,
			"title": "1. Arrival at the Great Gate",
			"line": "Welcome to the Taj Mahal. You are standing south of the great gateway. The complex was built between 1632 and 1653, on the orders of the Mughal emperor Shah Jahan, as a tomb for his wife, Mumtaz Mahal.",
			"audio_file": "guide_01.wav",
			"eye": Vector3(0.0, 3.4, 216.0),
			"look": Vector3(0.0, 15.0, 190.0),
		},
		{
			"id": 2,
			"title": "2. The Gate and the Garden",
			"line": "You are passing through the Great Gate, the Darwaza-i-Rauza. Its red sandstone is dressed with white marble. The gate is tall and deeply shadowed on purpose: the mausoleum appears suddenly, framed in the archway, as a reward for stepping through.",
			"audio_file": "guide_02.wav",
			"eye": Vector3(0.0, 3.3, 183.0),
			"look": Vector3(0.0, 9.0, 120.0),
		},
		{
			"id": 3,
			"title": "3. The Charbagh",
			"line": "This is a charbagh, a four-part garden, the Mughal image of paradise on earth. Two paths cross in the middle; each quarter is a raised lawn. The long channel mirrors the mausoleum, and cypress, a symbol of eternity, lines the axis.",
			"audio_file": "guide_03.wav",
			"eye": Vector3(0.0, 3.5, 138.0),
			"look": Vector3(0.0, 12.0, 50.0),
		},
		{
			"id": 4,
			"title": "4. The Plinth and the Minarets",
			"line": "Ahead, the mausoleum stands on a white marble plinth above the river terrace. Four minarets frame the tomb. They lean very slightly outward — commonly said to be a safeguard, so that if one fell it would fall away from the dome.",
			"audio_file": "guide_04.wav",
			"eye": Vector3(0.0, 3.9, 72.0),
			"look": Vector3(0.0, 24.0, 10.0),
		},
		{
			"id": 5,
			"title": "5. The Marble Facade",
			"line": "The walls are faced in white marble inlaid with semi-precious stones — jasper, jade, lapis lazuli, coral, carnelian — cut into flowers and arabesques: pietra dura. At the corners the marble is chamfered, so the building reads as an octagon.",
			"audio_file": "guide_05.wav",
			"eye": Vector3(0.0, 3.8, 46.0),
			"look": Vector3(0.0, 18.0, 26.0),
		},
		{
			"id": 6,
			"title": "6. The Octagonal Hall",
			"line": "Step through the great south arch. A short passage opens into an octagonal hall. Daylight enters through the tall arches on every side, filtering a soft white glow across the marble. The space gathers inward toward the dome above.",
			"audio_file": "guide_06.wav",
			"eye": Vector3(0.0, 4.0, 12.5),
			"look": Vector3(0.0, 9.0, 0.0),
		},
		{
			"id": 7,
			"title": "7. The Jali Screen and Cenotaphs",
			"line": "A marble screen, carved through with a fine lattice, surrounds two cenotaphs. The one at the centre is Mumtaz Mahal's; the slightly larger one beside it was added later for Shah Jahan. These are memorial cenotaphs; the graves lie in a crypt below.",
			"audio_file": "guide_07.wav",
			"eye": Vector3(0.3, 3.9, 8.4),
			"look": Vector3(-0.6, 3.2, -0.2),
		},
		{
			"id": 8,
			"title": "8. The Double Dome",
			"line": "Above the hall rises the great dome. It is a double dome: a tall outer shell for height, a lower inner vault for proportion. The whole is crowned by a gilded finial, said to combine a crescent with the kalash, a pot finial of Indian tradition.",
			"audio_file": "guide_08.wav",
			"eye": Vector3(0.0, 4.1, 6.4),
			"look": Vector3(0.0, 36.0, 0.0),
		},
		{
			"id": 9,
			"title": "9. The Riverfront",
			"line": "Beyond the mausoleum, the ground drops away to the river Yamuna. The northern face of the Taj was designed to be seen from the water. Garden, gate and tomb sit on a single axis: earth below, water around, marble reaching into the sky.",
			"audio_file": "guide_09.wav",
			"eye": Vector3(0.0, 3.9, -28.0),
			"look": Vector3(0.0, 8.0, -78.0),
		},
	]

static func load_audio_clip(audio_file: String) -> AudioStream:
	var path := "res://assets/audio/" + audio_file
	if ResourceLoader.exists(path):
		return load(path)
	return null
