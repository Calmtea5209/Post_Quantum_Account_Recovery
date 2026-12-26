// xpriv variant: proves knowledge of a parent private key from which one hardened step yields the public child private key.
// Unlike the original proposal, it also binds a context (chain ID, nonce, delegate) for a fair comparison with the seed variant.
#![no_main]
use hmac::{Hmac, Mac};
use k256::{elliptic_curve::PrimeField, Scalar};
use risc0_zkvm::guest::env;
use sha2::{Sha256, Sha512};
use std::io::Read;

risc0_zkvm::guest::entry!(main);

fn main() {
    // Witness: parent private key (32) || parent chain code (32) || index (4) || context (60)
    let mut w = [0u8; 128];
    env::stdin().read_exact(&mut w).unwrap();
    assert!(w[64] >= 0x80, "\u{5fc5}\u{9808}\u{662f} hardened \u{6b65}\u{9a5f}"); // "must be a hardened step"; escaped so the compiled bytes, and thus the image ID, stay unchanged
    let parent = Option::<Scalar>::from(Scalar::from_repr((<[u8; 32]>::try_from(&w[..32]).unwrap()).into())).unwrap();
    assert!(!bool::from(parent.is_zero()));

    let mut data = [0u8; 37];
    data[1..33].copy_from_slice(&w[..32]);
    data[33..].copy_from_slice(&w[64..68]);
    let mut mac = Hmac::<Sha512>::new_from_slice(&w[32..64]).unwrap();
    mac.update(&data);
    let out = mac.finalize().into_bytes();
    let tweak = Option::<Scalar>::from(Scalar::from_repr((<[u8; 32]>::try_from(&out[..32]).unwrap()).into())).unwrap();
    let child = parent + tweak;
    assert!(!bool::from(child.is_zero()));

    // HMAC over the intent keyed by the parent private key, analogous to the seed-derived tag in the draft
    let mut tag = Hmac::<Sha256>::new_from_slice(&w[..32]).unwrap();
    tag.update(b"rescue-xpriv/v1");
    tag.update(&w[68..]);
    tag.update(&child.to_bytes());

    env::commit_slice(&child.to_bytes());
    env::commit_slice(&out[32..]);
    env::commit_slice(&w[68..]);
    env::commit_slice(&tag.finalize().into_bytes());
}
