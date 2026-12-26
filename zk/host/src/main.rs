//! Benchmark: rescue-bench <image-id|prove> ELF [RECEIPT_PREFIX] < WITNESS
//! Execute only, no proof: rescue-bench exec ELF < one hex-encoded witness per line
use anyhow::{bail, Result};
use risc0_zkvm::{compute_image_id, Executor, ExecutorEnv, ExternalProver, Prover, ProverOpts};
use std::{env, fs, io::{self, Read}, time::Instant};

fn main() -> Result<()> {
    let a: Vec<_> = env::args().skip(1).collect();
    match a.iter().map(String::as_str).collect::<Vec<_>>().as_slice() {
        ["image-id", elf] => println!("{}", compute_image_id(&fs::read(elf)?)?),
        ["prove", elf, out] => {
            let mut witness = Vec::new();
            io::stdin().read_to_end(&mut witness)?;
            let elf = fs::read(elf)?;
            let image = compute_image_id(&elf)?;
            let prover = ExternalProver::new("local-r0vm", env::var("RISC0_SERVER_PATH")?);
            // SEGMENT_PO2: cycle limit per segment as a power of two; smaller values use less memory (default 20)
            let mut b = ExecutorEnv::builder();
            if let Ok(po2) = env::var("SEGMENT_PO2") { b.segment_limit_po2(po2.parse()?); }
            let env_ = b.write_slice(&witness).build()?;
            let t = Instant::now();
            let info = prover.prove_with_opts(env_, &elf, &ProverOpts::succinct().with_dev_mode(false))?;
            let prove = t.elapsed().as_secs_f64();
            let t = Instant::now();
            info.receipt.verify(image)?;
            let verify = t.elapsed().as_secs_f64() * 1e3;
            let seal = info.receipt.inner.succinct()?.get_seal_bytes();
            fs::write(format!("{out}.seal"), &seal)?;
            fs::write(format!("{out}.journal"), &info.receipt.journal.bytes)?;
            println!("prove_s={prove:.2} verify_ms={verify:.2} seal_bytes={} user_cycles={} total_cycles={} segments={} journal={}",
                seal.len(), info.stats.user_cycles, info.stats.total_cycles, info.stats.segments,
                hex::encode(&info.receipt.journal.bytes));
            // Tamper check: flipping one bit of the public output must make verification fail
            let mut bad = info.receipt.clone();
            bad.journal.bytes[0] ^= 1;
            println!("tampered_journal_rejected={}", bad.verify(image).is_err());
        }
        ["exec", elf] => {
            let elf = fs::read(elf)?;
            let exec = ExternalProver::new("local-r0vm", env::var("RISC0_SERVER_PATH")?);
            for line in io::stdin().lines() {
                let witness = hex::decode(line?.trim())?;
                let s = exec.execute(ExecutorEnv::builder().write_slice(&witness).build()?, &elf)?;
                println!("{} {} {}", s.segments.iter().map(|x| x.cycles as u64).sum::<u64>(), s.segments.len(),
                    hex::encode(&s.journal.bytes));
            }
        }
        // Outer control ID list required by the EIP-8425 verifier
        ["control-ids"] => for id in risc0_zkvm::ALLOWED_CONTROL_IDS { println!("{id}"); },
        _ => bail!("usage"),
    }
    Ok(())
}
