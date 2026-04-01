import csv
import statistics

import benchmark
from project_paths import BENCHMARK_SUMMARY_PATH


def main() -> None:
    ns = [10, 100, 500]
    reps = 3
    summary = []

    for n in ns:
        encs = []
        hes = []
        decs = []
        plains = []
        errors = []

        for i in range(reps):
            result = benchmark.run_once(n, seed=12345 + i)
            encs.append(result["t_enc_ms"])
            hes.append(result["t_he_ms"])
            decs.append(result["t_dec_ms"])
            plains.append(result["t_plain_ms"])
            errors.append(result["error"])

        def stats(values: list[float]) -> tuple[float, float]:
            return (statistics.mean(values), statistics.stdev(values) if len(values) > 1 else 0.0)

        enc_m, enc_s = stats(encs)
        he_m, he_s = stats(hes)
        dec_m, dec_s = stats(decs)
        plain_m, plain_s = stats(plains)
        err_m, err_s = stats(errors)

        summary.append(
            {
                "n": n,
                "t_enc_mean_ms": enc_m,
                "t_enc_std_ms": enc_s,
                "t_he_mean_ms": he_m,
                "t_he_std_ms": he_s,
                "t_dec_mean_ms": dec_m,
                "t_dec_std_ms": dec_s,
                "t_plain_mean_ms": plain_m,
                "t_plain_std_ms": plain_s,
                "error_mean": err_m,
                "error_std": err_s,
            }
        )

    keys = list(summary[0].keys())
    with BENCHMARK_SUMMARY_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        for row in summary:
            writer.writerow(row)

    print(f"Zapisano {BENCHMARK_SUMMARY_PATH.name}")
    print("n,t_enc_mean_ms+/-std,t_he_mean_ms+/-std,t_dec_mean_ms+/-std,t_plain_mean_ms+/-std,error_mean")
    for row in summary:
        print(
            f"{row['n']},"
            f"{row['t_enc_mean_ms']:.1f}+/-{row['t_enc_std_ms']:.1f},"
            f"{row['t_he_mean_ms']:.1f}+/-{row['t_he_std_ms']:.1f},"
            f"{row['t_dec_mean_ms']:.1f}+/-{row['t_dec_std_ms']:.1f},"
            f"{row['t_plain_mean_ms']:.3f}+/-{row['t_plain_std_ms']:.3f},"
            f"{row['error_mean']:.3e}"
        )


if __name__ == "__main__":
    main()
