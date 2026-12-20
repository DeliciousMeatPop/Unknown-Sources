// OpenXR 1.1 on a host without XR_EXT_local_floor (Virtual Desktop's runtime).
//
// LOCAL_FLOOR is a mandatory reference space in OpenXR 1.1, so a 1.1 instance
// is refused on such a host and the game is expected to retry with 1.0. Most
// do (Golf+). Some engines' plugins do not: Meta's OVRPlugin 1.115+ asks for
// 1.1 only, and without it the game's XR shuts down before its first frame
// (Tennis Esports). Venture can emulate LOCAL_FLOOR (LOCAL lowered to the STAGE
// floor), but letting every game through would change how working games run,
// so it is learned per game:
//
// - a launch where a 1.1 instance was refused and the game then drew no frame
//   marks the game (the mark is written at the refusal and taken back at the
//   first frame, so a crash or a stop counts as "no frame");
// - the next launches of a marked game get their 1.1 instance, with the floor
//   space emulated;
// - a game that draws frames is never marked, so it runs as it always did.
//
// The marks live in <data>/openxr-1.1.json: {"<package>": "pending"|"allowed"}.
//
//   VENTURE_OPENXR_1_1 = auto | on | off
//     auto (the default) learns as above; on lets every game's 1.1 instance
//     through; off refuses it for every game and learns nothing.
#pragma once
#include "common/json.h"
#include "common/paths.h"
#include <string>
#include <string_view>

namespace venture::xr::api_version {
enum class Mode { automatic, on, off };
Mode parse_mode(std::string_view value);
fs::path file(const fs::path& data);

// The pure decisions, exposed for tests.
// Whether a game with these marks gets its 1.1 instance.
bool allowed(const Json& marks, std::string_view package, Mode mode);
// The marks after a launch: refused (a 1.1 instance was refused) and drew (a frame was submitted).
Json after_launch(Json marks, std::string_view package, Mode mode, bool refused, bool drew);

// Selects this process's game: reads VENTURE_OPENXR_1_1 and the game's mark.
void begin(std::string_view package);
// Whether this game's 1.1 instance is let through on a host without XR_EXT_local_floor.
bool emulate_1_1();
// A 1.1 instance was refused because the host has no XR_EXT_local_floor.
void refused();
// The game submitted its first frame.
void first_frame();
} // namespace venture::xr::api_version
