#pragma once
#include <array>
#include <cstddef>
#include <cstdint>

// RX-only fixed packet profile, retained from the hardware-proven v5 bridge.
// Keep modem configuration out of the server-side decoder.
namespace rusbridge {
constexpr size_t PAYLOAD_BYTES = 16;
using Payload = std::array<uint8_t, PAYLOAD_BYTES>;

class Receiver {
 public:
  bool active() const { return active_; }
  float rssi() const { return rssi_; }
  uint32_t errors() const { return errors_; }

  template<class Radio> bool start(Radio *r, bool inverted) {
    return r && start(*r, inverted);
  }
  template<class Radio> bool stop(Radio *r) {
    return r && stop(*r);
  }
  template<class Radio> bool poll(Radio *r, uint32_t now, Payload &out) {
    return r && poll(*r, now, out);
  }

  template<class Radio> bool start(Radio &r, bool inverted) {
    if (active_) {
      if (inverted_ == inverted) return true;
      if (!stop(r)) return false;
    }
    r.set_idle();
    if ((read(r, 0x35, true) & 0x1f) != 1) return false;
    for (size_t i = 0; i < ADDRESSES.size(); ++i) saved_[i] = read(r, ADDRESSES[i]);
    const uint16_t sync = inverted ? 0x9969 : 0x6696;
    const std::array<uint8_t, 16> profile = {
      0x2F, uint8_t(sync >> 8), uint8_t(sync), uint8_t(PAYLOAD_BYTES),
      0x00, 0x00, 0x10, 0xB0, 0x71, 0xC8, 0x93, 0x06,
      0x35, 0x30, 0x03, 0x40
    };
    for (size_t i = 0; i < ADDRESSES.size(); ++i) write(r, ADDRESSES[i], profile[i]);
    strobe(r, 0x3A);
    active_ = true;
    inverted_ = inverted;
    partial_ = false;
    r.begin_rx();
    return true;
  }
  template<class Radio> bool stop(Radio &r) {
    if (!active_) return true;
    r.set_idle();
    if ((read(r, 0x35, true) & 0x1f) != 1) { ++errors_; return false; }
    strobe(r, 0x3A);
    for (size_t i = 1; i < ADDRESSES.size(); ++i) write(r, ADDRESSES[i], saved_[i]);
    write(r, ADDRESSES[0], saved_[0]);
    active_ = false;
    partial_ = false;
    return true;
  }
  template<class Radio> bool poll(Radio &r, uint32_t now, Payload &out) {
    if (!active_) return false;
    uint8_t count = read(r, 0x3B, true);
    bool stable = false;
    for (unsigned i = 0; i < 3; ++i) {
      uint8_t next = read(r, 0x3B, true);
      if (next == count) { stable = true; break; }
      count = next;
    }
    if (!stable) return false;
    if ((count & 0x80) || count > PAYLOAD_BYTES) { recover(r); return false; }
    if (count < PAYLOAD_BYTES) {
      if (count == 0) partial_ = false;
      else if (!partial_) { partial_ = true; partial_ms_ = now; }
      else if (uint32_t(now - partial_ms_) >= 120) recover(r);
      if (count == 0 && (read(r, 0x35, true) & 0x1f) == 1) r.begin_rx();
      return false;
    }
    if ((read(r, 0x35, true) & 0x1f) != 1) {
      if (!partial_) { partial_ = true; partial_ms_ = now; }
      else if (uint32_t(now - partial_ms_) >= 120) recover(r);
      return false;
    }
    const auto raw = read(r, 0x34, true);
    const int signed_rssi = raw < 128 ? raw : int(raw) - 256;
    rssi_ = signed_rssi * 0.5f - 74.0f;
    r.enable();
    r.transfer_byte(0xFF);
    for (auto &v : out) v = r.transfer_byte(0);
    r.disable();
    partial_ = false;
    strobe(r, 0x3A);
    r.begin_rx();
    return true;
  }
 private:
  static constexpr std::array<uint8_t, 16> ADDRESSES = {
    0x02, 0x04, 0x05, 0x06, 0x07, 0x08, 0x0D, 0x0E,
    0x0F, 0x10, 0x11, 0x12, 0x15, 0x17, 0x1B, 0x1C
  };
  std::array<uint8_t, ADDRESSES.size()> saved_{};
  bool active_ = false, inverted_ = false, partial_ = false;
  uint32_t partial_ms_ = 0, errors_ = 0;
  float rssi_ = -120.0f;
  template<class Radio> static uint8_t read(Radio &r, uint8_t reg, bool status = false) {
    r.enable(); r.transfer_byte(reg | (status ? 0xC0 : 0x80));
    auto v = r.transfer_byte(0); r.disable(); return v;
  }
  template<class Radio> static void write(Radio &r, uint8_t reg, uint8_t v) {
    r.enable(); r.transfer_byte(reg); r.transfer_byte(v); r.disable();
  }
  template<class Radio> static void strobe(Radio &r, uint8_t cmd) {
    r.enable(); r.transfer_byte(cmd); r.disable();
  }
  template<class Radio> void recover(Radio &r) {
    ++errors_; partial_ = false; r.set_idle();
    if ((read(r, 0x35, true) & 0x1f) == 1) {
      strobe(r, 0x3A); r.begin_rx();
    }
  }
};
inline Receiver receiver;

template<class Container>
bool valid_raw(const Container &v, int repeats, int wait_ms) {
  if (v.size() < 2 || v.size() > 512 || repeats < 1 || repeats > 5 ||
      wait_ms < 0 || wait_ms > 500) return false;
  uint32_t sum = 0;
  for (size_t i = 0; i < v.size(); ++i) {
    const auto n = v[i];
    if (!n || n < -100000 || n > 100000 || ((n > 0) != (i % 2 == 0))) return false;
    sum += n < 0 ? uint32_t(-n) : uint32_t(n);
    if (sum > 500000) return false;
  }
  return sum * uint32_t(repeats) + uint32_t(wait_ms) * 1000u * uint32_t(repeats - 1) <= 1000000u;
}
}  // namespace rusbridge
