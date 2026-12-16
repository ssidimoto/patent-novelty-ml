#!/bin/bash
# GPU job of the PaECTER stage, as run on the EPFL Kuma cluster (SLURM, course account cs-433).
# Submit from $PROJECT, the cluster folder that holds code/ (this repository), venv/, hf/ (Hugging Face cache) and logs/:
#   export PROJECT=/scratch/<you>/patent
#   cd $PROJECT && sbatch -J emb-focal slurm/gpu.sbatch scripts/gpu/embed.py --what focal --out $PROJECT/emb
# The full sequence of jobs is in README.md ("Full pipeline", step 4). Never copy data/locked/ to the cluster.
#SBATCH --account=cs-433
#SBATCH --partition=mig24gb
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=46G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x-%j.out
set -euo pipefail
B=${PROJECT:?set PROJECT to the project folder on the cluster}
source "$B/venv/bin/activate"
export HF_HOME=$B/hf HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
cd "$B/code"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
echo "CMD: $*"
python -I "$@"
