"""Patch DirtyFrag v1.19 for vivo V2463A (PD2463), kernel 6.6.89-android15-8-...-4k.
Replaces the embedded android15-6.6 dfroot.ko vermagic in libdfroot.so and re-signs (APK Sig v2).
"""
import zipfile, struct, hashlib, subprocess, os, shutil, sys

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, 'DirtyFrag-v1.19.apk')
OUT = os.path.join(BASE, 'DirtyFrag-v1.19-pd2463.apk')
TMP = os.path.join(BASE, 'unsigned_pd2463.apk')
SIGN = os.path.join(BASE, 'sign')

OLD = b'6.6.127-4k-g46a034eca005-dirty SMP preempt mod_unload modversions aarch64\x00'
NEW = b'6.6.89-android15-8-g1f71897ac249-abogki467805059-4k SMP preempt mod_unload modversions aarch64\x00'
assert len(NEW) == len(OLD) + 21

so = bytearray(open(os.path.join(BASE, 'lib/arm64-v8a/libdfroot.so'), 'rb').read())
pos = so.find(OLD)
assert pos > 0 and so.find(OLD, pos + 1) == -1, pos
# region after old vermagic: name=dfroot\0depends=\0 (21 bytes) -> total 95 bytes, same as NEW
region_end = pos + len(NEW)
assert so[pos + len(OLD):region_end] == b'name=dfroot\x00depends=\x00'
so[pos:region_end] = NEW
open(os.path.join(BASE, 'libdfroot-pd2463.so'), 'wb').write(so)
print('patched so vermagic at', hex(pos), 'len', len(so))

cert_der = open(os.path.join(SIGN, 'cert.der'), 'rb').read()
pub_der = open(os.path.join(SIGN, 'pub.der'), 'rb').read()

orig = zipfile.ZipFile(SRC)
with zipfile.ZipFile(TMP, 'w') as zout:
    for info in orig.infolist():
        data = orig.read(info.filename)
        if info.filename == 'lib/arm64-v8a/libdfroot.so':
            data = bytes(so)
        zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
        zi.compress_type = info.compress_type
        zi.external_attr = info.external_attr
        zi.internal_attr = info.internal_attr
        zi.create_system = info.create_system
        if info.compress_type == zipfile.ZIP_STORED:
            off = zout.fp.tell()
            pad = (-(off + 30 + len(info.filename.encode('utf-8')))) % 4
            if pad < 4:
                pad += 4
            zi.extra = struct.pack('<HH', 0xd935, pad - 4) + b'\x00' * (pad - 4)
        zout.writestr(zi, data)

data = open(TMP, 'rb').read()
eocd_pos = data.rfind(b'PK\x05\x06')
eocd = bytearray(data[eocd_pos:eocd_pos + 22])
cd_size = struct.unpack('<I', eocd[12:16])[0]
cd_offset = struct.unpack('<I', eocd[16:20])[0]
assert cd_offset + cd_size == eocd_pos, (cd_offset, cd_size, eocd_pos)
entries = data[:cd_offset]
cd = data[cd_offset:eocd_pos]
eocd_patched = bytearray(eocd)
struct.pack_into('<I', eocd_patched, 16, cd_offset)

def chunks(b):
    out = []
    for i in range(0, len(b), 1024 * 1024):
        c = b[i:i + 1024 * 1024]
        out.append(hashlib.sha256(b'\xa5' + struct.pack('<I', len(c)) + c).digest())
    return out

all_chunks = chunks(entries) + chunks(cd) + chunks(bytes(eocd_patched))
top = hashlib.sha256(b'\x5a' + struct.pack('<I', len(all_chunks)) + b''.join(all_chunks)).digest()

def lp(b):
    return struct.pack('<I', len(b)) + b

ALG = 0x0103  # RSASSA-PKCS1-v1_5 SHA-256
digests = lp(lp(struct.pack('<I', ALG) + lp(top)))
certs = lp(lp(cert_der))
attrs = lp(b'')
signed_data = digests + certs + attrs

sd_path = os.path.join(BASE, 'signed_data.bin')
sig_path = os.path.join(BASE, 'sig.bin')
open(sd_path, 'wb').write(signed_data)
subprocess.run(['openssl', 'dgst', '-sha256', '-sign', os.path.join(SIGN, 'key.pem'),
                '-out', sig_path, sd_path], check=True)
sig = open(sig_path, 'rb').read()

sigs = lp(lp(struct.pack('<I', ALG) + lp(sig)))
pub = lp(pub_der)
signer = lp(signed_data) + sigs + pub
v2_value = lp(lp(signer))

pair = struct.pack('<Q', 4 + len(v2_value)) + struct.pack('<I', 0x7109871a) + v2_value
size_of_block = len(pair) + 8 + 16
block = struct.pack('<Q', size_of_block) + pair + struct.pack('<Q', size_of_block) + b'APK Sig Block 42'

eocd_final = bytearray(eocd)
struct.pack_into('<I', eocd_final, 16, cd_offset + len(block))
out = entries + block + cd + bytes(eocd_final)
open(OUT, 'wb').write(out)
print('written', OUT, len(out), 'block', len(block), 'digest', top.hex()[:16])
