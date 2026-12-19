function syn = syn_rom()
%SYN_ROM  CRC remainder left by a single wrong bit, for each bit position (evaluated at compile time via coder.const).
%   syn(i) = remainder of the 112-bit word that is all zeros except bit i (1 = first bit sent), computed with the same
%   shift register as the decoders. The CRC is linear, so a message with exactly one wrong bit at position i leaves
%   remainder syn(i). All 112 values are different and nonzero, so a match names the bit to flip.
POLY = uint32(16774153);                     % 0xFFF409
MASK = uint32(16777215);
syn = zeros(1, 112, 'uint32');
for i = 1:112
    c = uint32(0);
    for b = 1:112
        fb = bitxor(bitand(bitshift(c, -23), uint32(1)), uint32(b == i));
        c = bitand(bitshift(c, 1), MASK);
        if fb == 1, c = bitxor(c, POLY); end
    end
    syn(i) = c;
end
end
