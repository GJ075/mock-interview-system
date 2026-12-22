#!/usr/bin/env bash
set -euo pipefail

# 备份 PostgreSQL 数据库（pg_dump + gzip）。数据库密码等只来自本地 .env，不写入备份脚本。
# 用法：./scripts/backup_db.sh [输出目录]
# 默认输出到仓库根目录 backups/（已加入 .gitignore，禁止提交备份文件）。

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUTPUT_DIR="${1:-${PROJECT_DIR}/backups}"
mkdir -p "${OUTPUT_DIR}"

if [[ -f "${PROJECT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_DIR}/.env"
  set +a
fi

DB_USER="${POSTGRES_USER:-postgres}"
DB_NAME="${POSTGRES_DB:-mock_interview}"
STAMP="$(date +%Y%m%d-%H%M%S)"
TARGET="${OUTPUT_DIR}/mock_interview-${STAMP}.sql.gz"

docker compose -f "${PROJECT_DIR}/docker-compose.yml" exec -T db \
  pg_dump -U "${DB_USER}" -d "${DB_NAME}" --no-owner --no-privileges \
  | gzip -c > "${TARGET}"

if [[ ! -s "${TARGET}" ]]; then
  echo "备份失败：输出文件为空 ${TARGET}" >&2
  exit 1
fi

echo "备份完成：${TARGET} ($(wc -c < "${TARGET}") bytes)"
