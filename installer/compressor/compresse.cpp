// BC7 compressor frozen for the mod's textures. bc7enc.cpp: Richard Geldreich, Jr., MIT license or public domain.
// Build it WITHOUT floating-point contraction: clang/gcc -O2 -ffp-contract=off, MSVC /O2 /fp:precise
#include "bc7enc.h"
#include <vector>
#include <thread>
#ifdef _WIN32
#define EXPORTE extern "C" __declspec(dllexport)
#else
#define EXPORTE extern "C"
#endif
EXPORTE void compresse(const uint8_t *im, uint8_t *o, int w, int h, int fils) {
    bc7enc_compress_block_init();
    bc7enc_compress_block_params p; bc7enc_compress_block_params_init(&p);
    int bw = w / 4, bh = h / 4;
    auto f = [&](int k) { for (int y = k; y < bh; y += fils) for (int x = 0; x < bw; x++) { uint8_t b[64]; for (int i = 0; i < 4; i++) for (int j = 0; j < 16; j++) b[i * 16 + j] = im[((y * 4 + i) * w + x * 4) * 4 + j]; bc7enc_compress_block(o + (y * bw + x) * 16, b, &p); } };
    std::vector<std::thread> t; for (int k = 0; k < fils; k++) t.emplace_back(f, k); for (auto &q : t) q.join();
}
