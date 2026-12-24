"""Compare OpenCore 1.0.8 AMD and reference Q32 coefficients offline."""
import argparse


def factors(hz, ns):
    forward = (10**9 << 32) // hz
    amd = (10**9 << 32) // forward
    reference = ((1 << 64) - 1) // forward
    return forward, amd, reference, (ns * amd) >> 32, (ns * reference) >> 32


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hz", type=int, nargs="*", default=[104803221, 2096064426])
    parser.add_argument("--ns", type=int, default=500000000)
    args = parser.parse_args()
    if not 1 <= args.ns < 2**64 or any(not 1 <= f <= 10**10 for f in args.hz):
        parser.error("use 1..10000000000 Hz and positive 64-bit ns")
    print("Hz t2n AMD_n2t reference_n2t AMD_ticks reference_ticks ratio")
    for frequency in args.hz:
        values = factors(frequency, args.ns)
        print(frequency, *values, f"{values[1] / values[2]:.10f}")
