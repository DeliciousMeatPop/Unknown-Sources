#include "xr/api_version.h"
#include "common/environment.h"
#include "common/log.h"
#include <exception>
#include <mutex>

namespace venture::xr::api_version {
namespace {
std::mutex mutex;
struct Process {
  std::string package;
  Mode mode = Mode::automatic;
  bool allow = false;    // this launch lets 1.1 through
  bool refused = false;  // this launch refused a 1.1 instance
  bool drew = false;     // this launch submitted a frame
};
Process& process() {
  static Process p;
  return p;
}
Json read_marks() {
  try {
    if (auto marks = paths::read_json(file(paths::data_dir())); marks.is_object()) return marks;
  } catch (const std::exception&) {
  }
  return Json::object();
}
void write_marks(const Json& marks) {
  try {
    paths::atomic_write(file(paths::data_dir()), marks.dump(2) + "\n");
  } catch (const std::exception& e) {
    log::warn("xr", "Cannot record the game's OpenXR 1.1 need: {}", e.what());
  }
}
// Writes the marks this launch leaves, when they differ from the file's.
void settle(const Process& p) {
  const auto before = read_marks();
  const auto after = after_launch(before, p.package, p.mode, p.refused, p.drew);
  if (after != before) write_marks(after);
}
} // namespace

Mode parse_mode(std::string_view value) {
  if (value == "on") return Mode::on;
  if (value == "off") return Mode::off;
  return Mode::automatic;
}
fs::path file(const fs::path& data) { return data / "openxr-1.1.json"; }

bool allowed(const Json& marks, std::string_view package, Mode mode) {
  if (mode == Mode::on) return true;
  if (mode == Mode::off || package.empty() || !marks.is_object()) return false;
  return marks.contains(std::string(package));
}

Json after_launch(Json marks, std::string_view package, Mode mode, bool refused, bool drew) {
  if (mode != Mode::automatic || package.empty()) return marks;
  if (!marks.is_object()) marks = Json::object();
  const std::string key(package);
  const auto mark = marks.contains(key) && marks[key].is_string() ? marks[key].get<std::string>() : std::string();
  if (mark == "allowed") return marks;  // learned: kept, whatever this launch did
  if (refused && !drew) marks[key] = "pending";
  else if (mark == "pending" && drew) marks.erase(key);
  return marks;
}

void begin(std::string_view package) {
  auto& p = process();
  std::lock_guard lock(mutex);
  p = {};
  p.package = package;
  const char* mode = environment::getenv("VENTURE_OPENXR_1_1");
  p.mode = parse_mode(mode ? mode : "");
  if (p.mode == Mode::on) {
    p.allow = true;
    log::info("xr", "OpenXR 1.1 is let through for every game (VENTURE_OPENXR_1_1=on)");
    return;
  }
  auto marks = read_marks();
  p.allow = allowed(marks, package, p.mode);
  if (!p.allow) return;
  // A pending mark is a launch that was refused 1.1 and drew nothing: this one is let through.
  if (marks[std::string(package)] != "allowed") {
    marks[std::string(package)] = "allowed";
    write_marks(marks);
  }
  log::info("xr", "{}: its last launch without OpenXR 1.1 never drew a frame; letting its 1.1 instance through "
            "(remembered in openxr-1.1.json)", package);
}

bool emulate_1_1() {
  std::lock_guard lock(mutex);
  return process().allow;
}

void refused() {
  auto& p = process();
  std::lock_guard lock(mutex);
  if (p.refused || p.mode != Mode::automatic || p.package.empty()) return;
  p.refused = true;
  // Written now, not at exit: a game that never draws is often stopped or crashes.
  if (!p.drew) settle(p);
}

void first_frame() {
  auto& p = process();
  std::lock_guard lock(mutex);
  if (p.drew) return;
  p.drew = true;
  if (p.refused) settle(p);  // it works with 1.0: the mark written at the refusal is taken back
}
} // namespace venture::xr::api_version
