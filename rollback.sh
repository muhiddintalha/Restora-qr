#!/usr/bin/env bash
# Önceki bir sürüme döner (sunucuda).
# Kullanım:  ./rollback.sh <etiket>      etiket = önceki commit SHA'sı
#            ./rollback.sh               son dağıtılan sürümleri listeler
set -euo pipefail
cd "$(dirname "$0")"

if [ $# -lt 1 ]; then
  echo "Kullanım: ./rollback.sh <etiket>"
  echo "Son dağıtılan sürümler (en yeni en altta):"
  tail -n 10 surumler.log 2>/dev/null || echo "  (henüz kayıt yok)"
  exit 1
fi

echo "[rollback] $1 sürümüne dönülüyor..."
exec ./dagit.sh "$1"
