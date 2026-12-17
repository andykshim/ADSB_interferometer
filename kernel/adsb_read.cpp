#include "adsb_mem.h"

static void load(const word_t *mem, unsigned n_samples, hls::stream<word_t> &s) {
    ap_uint<29> n_words = n_samples >> 4;       // round up to whole 512-bit words
    if ((n_samples & 15) != 0) n_words++;
load:
    for (ap_uint<29> k = 0; k < n_words; k++) {
#pragma HLS PIPELINE II=1
        s.write(mem[k]);
    }
}

// Header beat with the threshold, then one sample pair per clock.
static void feed(hls::stream<word_t> &s1, hls::stream<word_t> &s2, unsigned n_samples, int threshold, hls::stream<sample_t> &to_core) {
    sample_t h;
    h.data = (ap_uint<32>)threshold;
    h.keep = -1; h.strb = -1; h.last = 0;
    to_core.write(h);
    word_t w1 = 0, w2 = 0;
feed:
    for (unsigned k = 0; k < n_samples; k++) {
#pragma HLS PIPELINE II=1
        if ((k & 15) == 0) { w1 = s1.read(); w2 = s2.read(); }
        sample_t b;
        b.data = (ap_uint<32>(w2(31, 0)), ap_uint<32>(w1(31, 0)));
        b.keep = -1; b.strb = -1; b.last = (k == n_samples - 1);
        to_core.write(b);
        w1 >>= 32; w2 >>= 32;
    }
}

extern "C" void adsb_read(const word_t *rx1, const word_t *rx2, unsigned n_samples, int threshold, hls::stream<sample_t> &to_core) {
#pragma HLS INTERFACE m_axi port=rx1 bundle=gmem0 offset=slave depth=4096 max_read_burst_length=64
#pragma HLS INTERFACE m_axi port=rx2 bundle=gmem1 offset=slave depth=4096 max_read_burst_length=64
#pragma HLS INTERFACE axis port=to_core
#pragma HLS DATAFLOW
    hls::stream<word_t> s1("s1"), s2("s2");
#pragma HLS STREAM variable=s1 depth=128
#pragma HLS STREAM variable=s2 depth=128
    load(rx1, n_samples, s1);
    load(rx2, n_samples, s2);
    feed(s1, s2, n_samples, threshold, to_core);
}
