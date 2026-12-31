# Buildkite Agent di Render Workflow (8 CPU, timeout maksimum)

Satu run Render Workflow menjalankan satu Buildkite agent di plan
**`8c-32g` (8 CPU / 32 GB, $2.50/jam prorata per detik)** dengan
**timeout 86400 detik (24 jam, maksimum Render Workflows)**.

Agent dijalankan **tanpa** `--disconnect-after-job` dan **tanpa**
`--disconnect-after-idle-timeout`, jadi dia mengambil job terus-menerus
sampai salah satu ini terjadi:

- Render mencapai timeout 24 jam dan mematikan run (job yang sedang
  jalan ikut mati, agent tidak restart sendiri — trigger run baru),
- kamu cancel run-nya manual di Render, atau
- proses agent keluar karena error (task ditandai gagal, tidak di-retry).

Karena plan-nya fixed, **idle tetap bayar $2.50/jam**. Run penuh 24 jam
= **$60**. Kalau job sudah habis dan tidak ada kerjaan lagi, cancel
run-nya di Render supaya meterannya berhenti.

## 1. Siapkan Buildkite dulu (urutan ini wajib)

Queue harus sudah ada sebelum agent register, kalau tidak agent ditolak
dengan error `Could not find a queue named ...`.

1. Buildkite → **Agents** → **Default cluster** → **Queues** →
   **New Queue**. **Key** isi persis: `render`, type **Self-hosted**.
2. **Agents** → **Default cluster** → **Agent Tokens** → **New Token**.
   Pastikan token punya akses ke queue `render`. Simpan tokennya,
   jangan commit ke repo.

Kalau mau nama queue lain, buat queue dengan key itu dan set env
`BUILDKITE_QUEUE` di Render dengan nilai yang sama persis.

## 2. Push folder ini ke repo Git

Isi folder ini jadi root repo (GitHub/GitLab/Bitbucket):

```text
main.py          definisi task Render Workflow + menjalankan agent
Dockerfile       binary buildkite-agent resmi + Python + Render SDK
requirements.txt render>=1.17.0
.buildkite/      pipeline contoh buat verifikasi spek
```

Tidak ada `render.yaml` karena Blueprint Render belum mendukung field
Docker untuk workflow; service-nya dibuat lewat Dashboard (langkah 3).

## 3. Buat Workflow service di Render

1. Render Dashboard → **New** → **Workflow** → **Deploy it yourself**.
2. Link repo dari langkah 2.
3. Isi form:
   - **Language**: `Docker`
   - **Region**: bebas, pilih yang dekat
   - **Start Command**: `python main.py`
   - **Dockerfile Path**: `./Dockerfile` (kalau field-nya muncul)
4. Tambahkan environment variables:
   - `BUILDKITE_AGENT_TOKEN` = token dari langkah 1
   - `BUILDKITE_QUEUE` = `render`
5. Klik **Deploy Workflow** dan tunggu build selesai.

## 4. Jalankan agent

1. Buka workflow-nya → tab **Definitions** → pilih `buildkite_agent`.
2. Klik **Run Task**, input arguments isi `[]`, lalu jalankan.
3. Agent akan muncul di Buildkite → **Agents** dengan nama
   `render-<hostname>` dan tag `queue=render`.

Setiap klik Run Task = satu agent baru di mesin 8 CPU sendiri.
Jalankan beberapa run sekaligus kalau mau beberapa agent paralel
(masing-masing bayar $2.50/jam sendiri).

## 5. Verifikasi

Buat pipeline di Buildkite yang menunjuk ke repo ini, atau pakai step
ini di pipeline mana pun:

```yaml
steps:
  - label: "Cek spek agent Render"
    command: |
      echo "hostname: $(hostname)"
      echo "cpu: $(nproc)"
      free -h
    agents:
      queue: "render"
```

`nproc` harus menunjukkan `8`. File contohnya ada di
`.buildkite/pipeline.yml`.

## Catatan

- Job berjalan langsung di container agent (bukan Docker-in-Docker),
  jadi step yang butuh `docker build` tidak akan jalan. Tool yang
  tersedia: bash, git, git-lfs, curl, ssh client, Python 3.12.
  Butuh tool lain? Tambahkan ke `apt-get install` di Dockerfile.
- Filesystem tidak persisten: `/tmp/buildkite-builds` hilang saat run
  selesai. Jangan simpan state penting di agent.
- Env opsional: `BUILDKITE_AGENT_NAME` (nama agent),
  `BUILDKITE_AGENT_EXTRA_TAGS` (tag tambahan, format `k=v,k2=v2`).
- Crypto mining dilarang di Render (Acceptable Use Policy) dan bisa
  membuat akun disuspend. Starter ini untuk job CI biasa.
