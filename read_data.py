"""Read and plot local CSV files in data/ (or a supplied folder)."""

import argparse
import csv
from decimal import Decimal
import math
from pathlib import Path
import sys
from scipy.stats import linregress


def fixed_point_slope_bounds(T, dT_dt, errors, T_eq):
    """Find finite negative slope bounds, or None if no error bar is eligible."""
    candidates = []
    for temperature, derivative, error in zip(T, dT_dt, errors):
        lower, upper = temperature - error, temperature + error
        if lower <= T_eq <= upper:
            continue
        for endpoint in (lower, upper):
            slope = float(derivative / (endpoint - T_eq))
            if math.isfinite(slope) and slope < 0 and math.isfinite(-1 / slope):
                candidates.append((slope, (endpoint, derivative)))
    if not candidates:
        return None
    return min(candidates, key=lambda item: item[0]), max(candidates, key=lambda item: item[0])


def read_runs(path):
    path = Path(path)
    runs, results = {}, {}

    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        run_columns = [
            name for name in reader.fieldnames
            if name.startswith("Temperature Run")
        ]
        rows = list(reader)

    for name in run_columns:

        # Extract data for each run
        times = []
        temperatures = []
        temperature_errors = []

        for row in rows:
            if row["Time"].strip() and row[name].strip():
                times.append(float(row["Time"]))
                temperatures.append(float(row[name]))
                temperature_errors.append(10.0 ** Decimal(row[name].strip()).as_tuple().exponent)


        # Numerical derivatives (central differences)
        dT_dt = []
        T = []

        for i in range(1, len(times) - 1):
            derivative = (
                temperatures[i + 1] - temperatures[i - 1]
            ) / (times[i + 1] - times[i - 1])

            dT_dt.append(derivative)
            T.append(temperatures[i])

        # Linear regression: dT/dt = m*T + b
        fit = linregress(T, dT_dt)

        m = fit.slope
        b = fit.intercept

        # Check that the fit represents exponential cooling
        if m >= 0:
            print(f"{name}: Invalid cooling fit")
            continue

        # Calculate physical parameters
        tau = -1 / m
        T_eq = -b / m

        # Vary the intercept at fixed fitted tau to bound equilibrium temperature.
        equilibrium_limits = [t + tau * derivative + offset * error
                              for t, derivative, error in zip(T, dT_dt, temperature_errors[1:-1])
                              for offset in (-1, 1)]
        T_eq_min, T_eq_max = min(equilibrium_limits), max(equilibrium_limits)
        delta_teq = (T_eq_max - T_eq_min) / 2

        results[name] = {
            "x": T,
            "y": dT_dt,
            "temperature_error": temperature_errors[1:-1],
            "tau": tau,
            "T_eq": T_eq,
            "T_eq_min": T_eq_min,
            "T_eq_max": T_eq_max,
            "T_eq_mean": T_eq_min + delta_teq,
            "delta_teq": delta_teq,
            "slope": m,
            "intercept": b,
            "excluded_anchor_bars": sum(t - error <= T_eq <= t + error
                                        for t, error in zip(T, temperature_errors[1:-1])),
        }
        bounds = fixed_point_slope_bounds(T, dT_dt, temperature_errors[1:-1], T_eq)
        if bounds is not None:
            (m_min, m_min_point), (m_max, m_max_point) = bounds
            tau_from_m_min, tau_from_m_max = -1 / m_min, -1 / m_max
            delta_tau = (tau_from_m_max - tau_from_m_min) / 2
            results[name].update({
                "m_min": m_min, "m_max": m_max,
                "m_min_point": m_min_point, "m_max_point": m_max_point,
                "tau_from_m_min": tau_from_m_min, "tau_from_m_max": tau_from_m_max,
                "tau_mean": tau_from_m_min + delta_tau, "delta_tau": delta_tau,
            })

        runs[name] = {"time": times, "temperature": temperatures,
                      "temperature_error": temperature_errors,
                      "derivative": [math.nan, *dT_dt, math.nan]}

    return runs, len(rows), results



def plot_file(path, runs, results):
    """Plot each temperature derivative against temperature, with the fitted line."""
    try:
        import matplotlib
    except ModuleNotFoundError:
        raise SystemExit("Install dependencies first: python -m pip install -r requirements.txt")

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    rows = (len(results) + 1) // 2
    figure, axes = plt.subplots(
        rows, 2, figsize=(14, 3.6 * rows), squeeze=False, layout="constrained"
    )
    try:
        figure.suptitle(f"{path.name}: derivada de la temperatura frente a la temperatura", fontsize=16)
        for axis, (name, result) in zip(axes.flat, results.items()):
            x, y = result["x"], result["y"]
            axis.errorbar(x, y, xerr=result["temperature_error"], fmt="o",
                          color="#2266bb", markersize=2, elinewidth=0.6,
                          capsize=1.5, alpha=0.5, label="Mediciones ± error de temperatura")
            errors, T_eq = result["temperature_error"], result["T_eq"]
            fit_x = [min(T_eq, min(t - error for t, error in zip(x, errors))),
                     max(T_eq, max(t + error for t, error in zip(x, errors)))]
            fit_y = [result["slope"] * value + result["intercept"] for value in fit_x]
            axis.plot(fit_x, fit_y, color="#cc4422", linewidth=1.2, label="Ajuste lineal")
            if "m_min" in result:
                for key, color, label in (("m_min", "#339955", "Pendiente mínima"),
                                          ("m_max", "#8855bb", "Pendiente máxima")):
                    axis.axline((T_eq, 0), result[key + "_point"], color=color,
                                linestyle="--", linewidth=1, label=f"{label} = {result[key]:.4g}")
            axis.scatter([T_eq], [0], color="black", marker="x", s=30,
                         label="Equilibrio (T_eq, 0)", zorder=4)
            axis.set(
                title=name.replace("Temperature Run", "Serie de temperatura", 1),
                xlabel="Temperatura (°C)",
                ylabel="Derivada de la temperatura (\N{DEGREE SIGN}C/s)",
            )
            axis.yaxis.set_major_locator(MaxNLocator(nbins=4, steps=[1, 2, 5, 10]))
            axis.grid(alpha=0.25)
            axis.legend(fontsize=8)
            axis.spines[["top", "right"]].set_visible(False)

        for axis in list(axes.flat)[len(results):]:
            axis.set_visible(False)

        output = path.with_suffix(".png")
        figure.savefig(output, dpi=180, facecolor="white")
    finally:
        plt.close(figure)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", nargs="?", type=Path, default=Path(__file__).resolve().parent / "data",
        help="Folder containing CSV files (default: data/ beside this script).",
    )
    args = parser.parse_args(argv)
    if not args.folder.is_dir():
        parser.error(f"Folder does not exist: {args.folder}")

    paths = sorted(
        (path for path in args.folder.iterdir() if path.is_file() and path.suffix.lower() == ".csv"),
        key=lambda path: path.name.casefold(),
    )
    if not paths:
        print(f"No CSV files found in {args.folder}. Add a CSV file and run again.")
        return 0

    print("Temperature measurement uncertainty: +/-1 unit in the last recorded digit "
          "(2 decimals: +/-0.01 \N{DEGREE SIGN}C).")
    print("Tau bounds use only finite negative gradients, giving finite positive tau values.")
    failures = 0
    for path in paths:
        print(f"\nReading {path.name}")

        try:
            runs, count, results = read_runs(path)
            print(f"Processed {count} measurement rows.")

            for name, result in results.items():
                print(f"\n{name}:")
                print(f"  Intercept = {result['intercept']:.6f}")
                print(f"  Slope = {result['slope']:.6f}")
                print(f"  Tau = {result['tau']:.4f} s")
                print(f"  T_eq = {result['T_eq']:.4f} °C")
                print(f"  T_eq_min = {result['T_eq_min']:.4f}; T_eq_max = {result['T_eq_max']:.4f} °C")
                print(f"  T_eq_alt = {result['T_eq_mean']:.4f} +/- {result['delta_teq']:.4f} °C "
                      "(midpoint and half-range, fixed fitted tau)")
                if result["excluded_anchor_bars"]:
                    print(f"  Bars reaching T_eq excluded from bounds: {result['excluded_anchor_bars']}")
                if "m_min" in result:
                    print(f"  Slopes through (T_eq, 0): "
                          f"m_min = {result['m_min']:.6g}; m_max = {result['m_max']:.6g}")
                    print(f"  Tau_min = {result['tau_from_m_min']:.4f}; "
                          f"Tau_max = {result['tau_from_m_max']:.4f} s")
                    print(f"  Tau_alt = {result['tau_mean']:.4f} +/- {result['delta_tau']:.4f} s "
                          "(midpoint and half-range)")
                else:
                    print("  Tau_alt unavailable: no finite negative gradients from eligible error bars.")

            output = plot_file(path, runs, results)
            print(f"Saved {output.name}")

        except (OSError, UnicodeError, csv.Error,
            ValueError, KeyError, TypeError) as error:
            print(f"Could not process {path.name}: {error}",
                file=sys.stderr)
            failures += 1

    print(f"\nProcessed {len(paths) - failures} of {len(paths)} CSV files; {failures} failed.")

    return 1 if failures else 0



if __name__ == "__main__":
    raise SystemExit(main())
