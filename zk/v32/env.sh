# Tools for RISC Zero 3.2.0 (fixes GHSA-2hwm-f3w3-mqh4); everything else comes from the parent env.sh
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
export PATH=$Z/v32/bin:$PATH RISC0_SERVER_PATH=$Z/v32/bin/r0vm
