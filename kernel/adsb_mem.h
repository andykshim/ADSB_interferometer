// Memory side of the ADS-B kernel: adsb_read feeds the core shell from HBM, adsb_write stores its records in HBM.
#pragma once
#include <ap_axi_sdata.h>
#include <ap_int.h>
#include <hls_stream.h>

typedef ap_uint<512> word_t;               // one HBM word: 16 complex samples, or one record
typedef ap_axiu<64, 0, 0, 0> sample_t;     // {q2, i2, q1, i1}; see adsb_core_axis.v for both stream formats
typedef ap_axiu<512, 0, 0, 0> record_t;

extern "C" {
// rx1, rx2: raw SC16 files as they are (interleaved int16 I, Q). threshold = floor(3 * median strength).
void adsb_read(const word_t *rx1, const word_t *rx2, unsigned n_samples, int threshold, hls::stream<sample_t> &to_core);

// out[0] = summary: word 0 samples processed, 1 messages found, 2 messages stored, 15 = 2
// out[1..] = messages (format in adsb_core_axis.v). Messages beyond max_records are counted but not stored.
void adsb_write(word_t *out, unsigned max_records, hls::stream<record_t> &from_core);
}
