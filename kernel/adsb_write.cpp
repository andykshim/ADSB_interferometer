#include "adsb_mem.h"

extern "C" void adsb_write(word_t *out, unsigned max_records, hls::stream<record_t> &from_core) {
#pragma HLS INTERFACE m_axi port=out bundle=gmem2 offset=slave depth=4096
#pragma HLS INTERFACE axis port=from_core
    unsigned stored = 0;
    word_t end = 0;
    bool done = false;
store:
    while (!done) {                        // messages are at least 290 clocks apart, so this loop needn't be fast
#pragma HLS PIPELINE off
#pragma HLS LOOP_TRIPCOUNT min=1 max=20000
        record_t r = from_core.read();
        if (r.last) {
            end = r.data;
            done = true;
        } else if (stored < max_records) {
            out[1 + stored] = r.data;
            stored++;
        }
    }
    end(95, 64) = stored;
    out[0] = end;
}
