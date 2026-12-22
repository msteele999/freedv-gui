"""Offline reference-vector generator. Never imports or executes the codec under test.

Input is HRA_56_56.h from backend b574f82b62d8e09a4213b9e83ee65ccc76b2b273.
Equations transcribed independently from that revision's rade_text.cpp and
ldpc_encode.cpp, and the pre-migration W2MWS V2 wire format. Does not decode,
run FreeDV, build code, or regenerate expected values during tests.
"""
import argparse
import hashlib
import json
import pathlib
import re

MATRIX_SHA256 = "d6391bdffe6462dc182797963bf373c2ef5eeef54acefdcb1a46316bb43e1a91"

def crc(data):
    result = 0
    for value in data:
        result ^= value
        for _ in range(8):
            result = ((result << 1) ^ (0x1d if result & 128 else 0)) & 255
    return result

def encode(message, matrix):
    word = list(message)
    for row in range(56):
        word.append((sum(message[j] * matrix[row][j] for j in range(56)) +
                     (word[-1] if row else 0)) % 2)
    return word

def legacy(text, matrix, corrupt_crc=False):
    alphabet = "\0&'()*+,-.0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ/"
    chars = [alphabet.index(c) for c in text[:8].upper() if c in alphabet[1:]]
    checksum = crc(chars) ^ int(corrupt_crc)
    payload = checksum | sum(c << (8 + 6*i) for i, c in enumerate(chars))
    word = encode([(payload >> i) & 1 for i in range(56)], matrix)
    ordered = [0] * 112
    for i in range(56):
        ordered[2*((37*i) % 56):2*((37*i) % 56)+2] = word[2*i:2*i+2]
    constellation = {(0,0):(1,0), (0,1):(0,1), (1,0):(0,-1), (1,1):(-1,0)}
    samples = [x for i in range(56) for x in constellation[tuple(ordered[2*i:2*i+2])]]
    expected = ''.join(alphabet[c] for c in chars)
    return expected, samples

def v2(text, matrix):
    alphabet = "\0" + "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ/"
    chars = [alphabet.index(c) for c in text.upper() if c in alphabet[1:]][:32]
    count = max(1, (len(chars)+7)//8)
    result = []
    for block in range(count):
        chunk = chars[8*block:8*block+8]
        chunk += [0] * (8-len(chunk))
        packed = 0
        for c in chunk:
            packed = packed*38+c
        last = block == count-1
        payload = crc([block | (4 if last else 0)] + chunk) | (last << 8) | (block << 9) | (packed << 11)
        word = encode([(payload >> i) & 1 for i in range(56)], matrix)
        ordered = [0]*112
        for i in range(112):
            ordered[(37*i) % 112] = word[i]
        result.extend(1-2*b for b in ordered)
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('reference_matrix', type=pathlib.Path)
    parser.add_argument('output', type=pathlib.Path)
    args = parser.parse_args()
    raw = args.reference_matrix.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MATRIX_SHA256:
        raise ValueError('Not the frozen old backend matrix')
    numbers = [int(x) for x in re.findall(r'\b[01]\b', raw.decode().split('= {',1)[1])]
    if len(numbers) != 56*112:
        raise ValueError('Unexpected matrix dimensions')
    matrix = [numbers[i*112:(i+1)*112] for i in range(56)]
    cases = []
    for text in ['', 'K6AQ','k1abc/p','ABCDEFGH','VE3/KG6AOV/MM']:
        expected, symbols = legacy(text, matrix)
        cases.append({'input':text, 'decoded':expected, 'symbols':symbols})
    v2cases = [{'input':t, 'symbols':v2(t,matrix)} for t in ['K6AQ','VE3/KG6AOV/MM']]
    lines = ['// Frozen independent protocol reference. See generate_vectors.py and provenance.json.',
             '#ifndef W2MWS_TEXT_GOLDEN_H', '#define W2MWS_TEXT_GOLDEN_H',
             '#include <array>', 'namespace golden {',
             'struct V1 { const char* input; const char* decoded; std::array<float,112> symbols; };',
             'inline const V1 v1[] = {']
    for c in cases:
        lines.append('{'+json.dumps(c['input'])+','+json.dumps(c['decoded'])+',{{'+','.join(map(str,c['symbols']))+'}}},')
    lines += ['};', 'inline const float bad_crc[] = {' + ','.join(map(str, legacy('K6AQ', matrix, True)[1])) + '};', 'struct V2 { const char* text; const float* symbols; int count; };']
    for i,c in enumerate(v2cases):
        lines.append('inline const float v2_'+str(i)+'[] = {'+','.join(map(str,c['symbols']))+'};')
    lines.append('inline const V2 v2[] = {')
    for i,c in enumerate(v2cases):
        lines.append('{'+json.dumps(c['input'])+',v2_'+str(i)+','+str(len(c['symbols']))+'},')
    lines += ['};','}','#endif // W2MWS_TEXT_GOLDEN_H','']
    args.output.write_text('\n'.join(lines), encoding='utf-8', newline='\n')

if __name__ == '__main__':
    main()
