// C test for adsb_read and adsb_write (the core itself is tested in tb_core_axis.v).
#include "../adsb_mem.h"
#include <cstdio>
#include <cstdlib>
#include <vector>

int main() {
    int bad = 0;
    // reader: lengths that do and don't fill the last word
    for (unsigned n : {1u, 16u, 1000u, 4097u}) {
        std::vector<word_t> a(4096), b(4096);
        auto val = [](unsigned ch, unsigned k, unsigned iq) { return (ap_uint<16>)(k * 7919 + ch * 101 + iq * 13 - 2048); };
        for (unsigned k = 0; k < n; k++) {
            unsigned lo = (k % 16) * 32;
            a[k / 16](lo + 15, lo) = val(1, k, 0); a[k / 16](lo + 31, lo + 16) = val(1, k, 1);
            b[k / 16](lo + 15, lo) = val(2, k, 0); b[k / 16](lo + 31, lo + 16) = val(2, k, 1);
        }
        hls::stream<sample_t> s("samples");
        adsb_read(a.data(), b.data(), n, 1416, s);
        sample_t h = s.read();
        bad += h.data != 1416 || h.last;
        for (unsigned k = 0; k < n; k++) {
            sample_t x = s.read();
            bad += x.data(15, 0) != val(1, k, 0) || x.data(31, 16) != val(1, k, 1) || x.data(47, 32) != val(2, k, 0) ||
                   x.data(63, 48) != val(2, k, 1) || x.last != (k == n - 1);
        }
        bad += !s.empty();
        printf("read n=%u: %d errors so far\n", n, bad);
    }
    // writer: room for everything, no messages at all, and too many messages
    for (auto c : std::vector<std::pair<unsigned, unsigned>>{{5, 100}, {0, 100}, {9, 4}}) {
        std::vector<word_t> out(4096, word_t(0));
        hls::stream<record_t> s("records");
        for (unsigned k = 0; k <= c.first; k++) {
            record_t r;
            r.data = 0; r.keep = -1; r.strb = -1; r.last = k == c.first;
            r.data(31, 0) = r.last ? 77777 : 1000 + k;
            r.data(63, 32) = r.last ? c.first : 0;
            r.data(511, 480) = r.last ? 2 : 1;
            s.write(r);
        }
        adsb_write(out.data(), c.second, s);
        unsigned want = c.first < c.second ? c.first : c.second;
        bad += out[0](31, 0) != 77777 || out[0](63, 32) != c.first || out[0](95, 64) != want || out[0](511, 480) != 2;
        for (unsigned k = 0; k < want; k++) bad += out[1 + k](31, 0) != 1000 + k;
        bad += out[1 + want] != 0;
        printf("write %u messages, room for %u: %d errors so far\n", c.first, c.second, bad);
    }
    printf(bad ? "FAILED\n" : "PASSED\n");
    return bad != 0;
}
