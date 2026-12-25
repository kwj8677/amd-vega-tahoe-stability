# Vega on Tahoe · 안정성 실험실

![Tahoe](https://img.shields.io/badge/macOS-Tahoe_26.x-171717)
![Vega](https://img.shields.io/badge/AMD-Ryzen_Vega_iGPU-b52623)
![Scope](https://img.shields.io/badge/tested-ASUS_VivoBook_X512DA-166354)
[![OpenCore](https://img.shields.io/badge/OpenCore-1.0.8-295b89)](https://github.com/acidanthera/OpenCorePkg/releases)
[![NootedRed](https://img.shields.io/badge/NootedRed_fork-pre.4-8538ac)](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4)
[![MIT](https://img.shields.io/badge/license-MIT-21735e)](LICENSE)
[![CI](https://github.com/kwj8677/amd-vega-tahoe-stability/actions/workflows/ci.yml/badge.svg)](https://github.com/kwj8677/amd-vega-tahoe-stability/actions/workflows/ci.yml)
[![한국어](https://img.shields.io/badge/docs-KO-315898)](README.ko.md)

[심층 분석 보고서](docs/deep-root-cause-analysis.md) · [English](README.md) · [v1.0.0](CHANGELOG.md)

Metal 3가 잡혀도 부팅 111초 만에 다른 CPU의 응답이 끊겼어. 다음 부팅에서 건진 패닉과 그래픽 구성 네 가지를 대조하고, 부팅 설정을 건드리기 전에 로컬에서 작은 부하부터 걸어 봐.

> **실기 검증 한 대** · ASUS VivoBook X512DA · Ryzen 5 3500U · Vega 8 · BIOS 318 · Tahoe 26.7.4 / 25G429 · OpenCore 1.0.8
>
> 부하 시험법과 패닉 판독법, 타이머 계산은 다른 라이젠 베가에서도 비교할 수 있어. XHC1 경로와 메서드 이름 변경은 이 펌웨어 전용이야.

**TL;DR** — 가속 상태로 짧은 시험 두 번 통과. 다음 부팅에서 뒤늦게 저장된 패닉까지 확인해.

## 패닉이 기록되는 경로

```mermaid
flowchart LR
    OC["OpenCore 1.0.8"] --> K["XNU · pmap and TSC"]
    K --> D["NootedRed"]
    D --> M["Metal 3"]
    M --> W["WindowServer"]
    F["-NRedDisplayFix"] --> D
    C["CSR 430A0000"] --> P["System integrity policy"]
    P --> W
    A["Anonymous mmap pressure"] --> V["VM faults and reclamation"]
    V --> K
    K -->|IPI timeout| H["pmap.c:3101"]
```

화살표는 의존 관계와 관측 위치야. 타임아웃으로 기다리던 CPU는 알 수 있어. 상대 CPU가 늦어진 이유는 아직 몰라.

## 증상별 다음 측정

```mermaid
flowchart TD
    S{증상} -->|TLB| P[요청 CPU와 최종 마스크 판독]
    P -->|본문 잘림| N[NMI 표본 분리]
    P -->|본문 확보| G[가속 유무 대조]
    S -->|WindowServer| W[서명 위반 먼저 확인]
    S -->|즉시 깸| X[PMCSR과 수면 시간 대조]
    S -->|en0| E[스위치 수신 측정]
    S -->|타이머 오차| T[역계수 두 개 계산]
```

## 실측 결과

상한 14 GiB의 익명 mmap 시험이야. 비가속 두 번째 기록은 같은 카운터가 재확인된 대조군 한 건으로 세었어. [공식 릴리스](https://github.com/ChefKissInc/NootedRed/releases/tag/v0.8.10)

### Before / After

| 단계 | 구성 | 단기 시험 | 관측 |
| --- | --- | --- | --- |
| Before | 로컬 0.9.0 | **FAIL** | 93.78 / 103.59 / 120.03 s |
| Before | ChefKissInc/NootedRed v0.8.10 | **FAIL** | 111.342 s · CPU 2 TLB flush timeout · CPU 0/5 spinlock timeout · pid 0 `kernel_task` |
| After | [NootedRed v1.0.0-pre-release.4](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4) + `-NRedDisplayFix` + `csr-active-config 430A0000` | **2/2 PASS** · 24/24 × 2 | Metal 3 + AMDRadeonX5000MTLDriver · 관측 패닉 0건 |
| Control | 가속 끔 | **2/2 PASS** · 24/24 × 2 | 화면 기능 제한과 처리량 감소 |

단기 극한 익명 mmap · 상한 14 GiB. 가속 구성은 세 항목이 함께 바뀌어 개별 효과가 분리되지 않았어.

| 시험 | 부하 / 가동 시간(초, 근사) | 접근량(GiB) | Pageouts | 최종 Swapouts | 완료 수 |
| --- | --- | --- | --- | ---: | --- |
| 포크 1 | 287 / 390 | 9 → 10.5 → 12 | 0 → 1,067 → 1,770 → 3,571 | 648,378 | 24/24 |
| 포크 2 | 295 / 383 | 9 → 10.5 → 12 | 0 → 2,172 → 2,573 → 2,802 | 476,958 | 24/24 |
| 비가속 1 | — | — | 0 → 574 → 2,330 → 3,638 | 294,464 | 24/24 |
| 비가속 2 | — | — | 0 → 1,118 → 1,187 → 2,808 | 474,047 | 24/24 |

최대 접근량은 12,884,901,888 B야. 포크 첫 시험에서 압축기에 저장된 페이지는 507,767개였고 재시험에서 새 패닉은 0건이었어. 매 구간 작업자는 8개야. 대시는 미기록 또는 해당 없음이야. [대조군과 실패 스택](docs/screen.md)

> [!IMPORTANT]
> 통과 구성별 **n=2**야. 포크 바이너리와 화면 인자, SIP 값을 함께 바꿔 개별 효과는 몰라. 앞서 00000000에서 DisplayFix를 썼을 때 WindowServer가 서명 위반으로 강제 종료됐어. 30분 이상 연속 검증은 남아 있어.
>
> SSDT-X1PRW는 정적 검토만 했고 실제 S3는 미검증이야. en0 첫 스위치 수신과 OpenCore 계수 차이가 패닉을 일으켰는지도 확인 전이야.

**S3 실기 기록 · 2026-12-26** · 65차에서 조기 기상이 멈췄고 RTC로 151초, 149초 만에 깨어났어. 67b에서 블루투스를 껐다 켜는 방법은 두 번 통과했어. XHC1 복원에 성공해도 허브 연결은 끊겼어. 빠른 재시작 시험에선 기상 후 약 3.3–3.5초 만에 스캔했지만 75차는 새 데몬이 스캔했어. 배터리에서만 동작하는 가드는 모의 시험을 통과했고 실제 덮개 수면은 미검증이야. [70–76차 실측](docs/sleep-bluetooth-rounds.md)

**실패 지점** · 로컬 빌드는 103.591초에 `pmap.c:3101` IPI 타임아웃과 CPU 4의 NMIPI TLB 응답 지연이 잡혔어. 공식 빌드는 pid 0 `kernel_task`에서 CPU 2 TLB 타임아웃과 CPU 0·5 스핀락 타임아웃이 함께 남았어. [스택과 복구 순서](docs/screen.md)

[OpenCore 설정 조각과 복원 절차](config/recommended-snippets.md)

## 빠른 시작

저장소 최상위에서 Python 3.9 이상으로 실행해. 상한을 미리 보고 작업을 저장한 뒤 작은 부하를 걸어. 공개판은 고정 용량이고 현장판은 가변 부하였어.

```sh
python3 tools/pressure.py --dry-run --mib 14336 --workers 8 --rounds 3 --seconds 60 --extreme
python3 tools/pressure.py --run --mib 16 --workers 2 --seconds 1
python3 tools/timer.py
```

### 시험 설정 · 시스템 보호 완화

독립 복구 수단을 갖춘 실험용 사본에서만 비교해. 이 값은 파일 시스템, 확장, NVRAM, 인증된 루트 보호를 낮춰.

[Audit](docs/screen.md) · [TOML](reference/screen.toml) · [Fork](https://github.com/steve12311/NootedRed/releases/tag/v1.0.0-pre-release.4)

```text
Kernel / Emulate / DummyPowerManagement = true
Kernel / Add / AMDRyzenCPUPowerManagement.kext / Enabled = false
Kernel / Add / SMCAMDProcessor.kext / Enabled = false
NVRAM / Add / boot-args (append only) = -NRedDisplayFix
NVRAM / Add / csr-active-config (Data, hex) = 430A0000
```

재부팅 후 라데온과 Metal을 확인하고 로드된 확장과 보호 상태를 설정값과 대조해.

```sh
csrutil status
csrutil authenticated-root status
nvram boot-args | grep -o -- '-NRedDisplayFix'
nvram csr-active-config | tail -n 1
sysctl -n kern.bootargs
kmutil showloaded | grep -Ei 'Lilu|NootedRed|AMDRyzenCPUPowerManagement|SMCAMDProcessor'
system_profiler SPDisplaysDataType | grep -Ei 'Metal|Radeon'
```

macOS 출력 전문은 남아 있지 않아. 화면 인자와 데이터 바이트 43 0A 00 00, AMD 보조 확장 두 개의 미로드, Radeon Metal 활성 상태를 확인해. SIP와 인증 루트 상태는 각각 대조해.

## 터미널 실측 예시

리눅스에서 직접 실행한 결과야. 반복 횟수와 경과 시간은 달라질 수 있어. 판독기 입력은 합성 예시야.

```console
$ python3 tools/pressure.py --dry-run --mib 14336 --workers 8 --rounds 3 --seconds 60 --extreme
14336 MiB total | 8 workers | rounds=3 | 60 s target per round
DRY RUN | no mapping created

$ python3 tools/pressure.py --run --mib 16 --workers 2 --seconds 1
16 MiB total | 2 workers | rounds=1 | 1 s target per round
Round 1/1 | mapping
Verified sweeps by worker: [439, 436]
PASS | 2/2 worker results | 1.00 s

$ printf '%s\n' 'panic(cpu 4 caller 0x0): Uninterruptible processor(s): CPU bitmap: 0x88, NMIPI acks: 0x0' | python3 tools/panic.py
{
  "panic_cpu": 4,
  "final_mask": "0x88",
  "waiting_for": [
    3,
    7
  ],
  "snapshots": [],
  "uptime_ns": null
}

$ python3 tools/timer.py
Hz t2n AMD_n2t reference_n2t AMD_ticks reference_ticks ratio
104803221 40981252818 104803221 450126406 12200700 52401610 0.2328306440
2096064426 2049062635 2096064426 9002528160 244014014 1048032213 0.2328306437
```

**현장 기록 · 회수한 보고서에서 식별 정보를 빼고 항목별로 재구성**

```text
103.591 s   pmap.c:3101   IPI timeout
CPU 4       NMIPI TLB flush timeout
AMDRadeonX5000 getHardwareDiagnosisReport
  → IOAccelEventMachine2::hardwareErrorEvent
  → restart_channel(IOAccelFIFOChannel)

111.342 s   CPU 2 TLB flush timeout
CPU 0 / 5   spinlock timeout
pid 0       kernel_task
```

## 저장소 구성

```text
.github/workflows/   Ubuntu CI
docs/                심층 분석과 실측표, 실험 절차
config/              OpenCore XML
reference/           TOML + ASL
tools/               pressure · panic · timer
tests/               단위 시험과 공개 전 검사
```

## 결과 제보 방법

통과와 실패를 모두 적고 부팅 횟수, 완료한 작업량, 다음 부팅에서 확인한 결과를 알려 줘. 원본 로그는 로컬에만 보관해. [CONTRIBUTING](CONTRIBUTING.md)

## 문서 지도

- [패닉 15건과 실험 설계 5개](docs/deep-root-cause-analysis.md)
- [부하 시험과 중단 조건](docs/pressure.md) · [패닉 판독](docs/panic.md) · [타이머 계산](docs/timer.md)
- [절전](docs/wake.md) · [S3 수면과 블루투스 후속 분석](docs/sleep-bluetooth.md) · [70–76차 실측](docs/sleep-bluetooth-rounds.md) · [유선랜](docs/wired.md) · [전체 문서](docs/README.md)

## 기여 프로젝트와 출처

- **그래픽** · [steve12311/NootedRed](https://github.com/steve12311/NootedRed) · [ChefKissInc/NootedRed](https://github.com/ChefKissInc/NootedRed)
- **부팅과 주입** · [acidanthera/OpenCorePkg](https://github.com/acidanthera/OpenCorePkg) · [acidanthera/Lilu](https://github.com/acidanthera/Lilu)
- **CPU와 전력** · [acidanthera/CpuTscSync](https://github.com/acidanthera/CpuTscSync) · [ChefKissInc/ForgedInvariant](https://github.com/ChefKissInc/ForgedInvariant) · [AMD-OSX/AMD_Vanilla](https://github.com/AMD-OSX/AMD_Vanilla) · [DrogaBox/ryzenstatus-utils](https://github.com/DrogaBox/ryzenstatus-utils) · [trulyspinach/SMCAMDProcessor](https://github.com/trulyspinach/SMCAMDProcessor)
- **커널과 유선랜** · [apple-oss-distributions/xnu](https://github.com/apple-oss-distributions/xnu) · [torvalds/linux](https://github.com/torvalds/linux) · [AmeerJ97/rtl8153-macos-legacy-ecm-workaround](https://github.com/AmeerJ97/rtl8153-macos-legacy-ecm-workaround)

[MIT](LICENSE) · [참여 방법](CONTRIBUTING.md) · 소스만 배포해. 아래 명령으로 도구와 참조 파일의 SHA-256을 확인해.

```sh
shasum -a 256 tools/*.py reference/*
```
