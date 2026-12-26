# Environment for the CUDA build of r0vm. GPU_UUID accepts an index or a UUID (nvidia-smi -L); default is GPU 0.
. "$(dirname "${BASH_SOURCE[0]}")/../env.sh"
export CUDA_HOME=${CUDA_HOME:-/usr/local/cuda-13.2}
export PATH=$CUDA_HOME/bin:$PATH NVCC_APPEND_FLAGS=${NVCC_APPEND_FLAGS:--arch=sm_89}
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=${GPU_UUID:-0}
export RISC0_SERVER_PATH=$Z/gpu/r0vm-cuda
