// SPDX-License-Identifier: GPL-3.0-or-later
// The NDK has no stable crypto API for native code. Sharing a debug report
// (PrivateBin's encryption) is the only user, and it says so instead of
// failing to link; random bytes come from the kernel.
#include "common/crypto.h"
#include <stdexcept>
#include <sys/random.h>

namespace venture::crypto {
namespace {
[[noreturn]] void unavailable() {
  throw std::runtime_error("Sharing a debug report is not available in the Android build yet. "
                           "Open the logs folder and attach the report file instead.");
}
} // namespace
Bytes random_bytes(std::size_t count) {
  Bytes out(count);
  for (std::size_t at = 0; at < count;) {
    const auto got = getrandom(out.data() + at, count - at, 0);
    if (got <= 0) throw std::runtime_error("Cannot read random bytes");
    at += std::size_t(got);
  }
  return out;
}
Bytes pbkdf2_sha256(std::span<const std::uint8_t>, std::span<const std::uint8_t>, std::uint32_t, std::size_t) {
  unavailable();
}
Bytes aes256_gcm_encrypt(std::span<const std::uint8_t>, std::span<const std::uint8_t>, std::span<const std::uint8_t>,
                         std::span<const std::uint8_t>) {
  unavailable();
}
Bytes aes256_gcm_decrypt(std::span<const std::uint8_t>, std::span<const std::uint8_t>, std::span<const std::uint8_t>,
                         std::span<const std::uint8_t>) {
  unavailable();
}
} // namespace venture::crypto
