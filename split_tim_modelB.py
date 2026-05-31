#!/usr/bin/env python3
"""
split_tim.py

Read a timefile (.tim) and create three new .tim files:

1) <input>_inf.tim - uses the inf TOA and its error (TOA_inf, TOA_inf_err) as the main -TOA and -TOA_err
   and sets frequency and pp_dm (and their errors) to 0.0.

2) <input>_std.tim - uses the normal TOA and TOA_err (TOA, TOA_err) and preserves frequency and pp_dm.

3) <input>_2fac.tim - uses TOA_inf for TOA (3rd col & -TOA), original error for error (4th col & -TOA_err),
   sets frequency and pp_dm to 0.0, and sets pp_dme to 1e-6*sqrt(TOA_inf_err^2 - TOA_err^2).

Usage: python3 split_tim.py /path/to/input.tim

The script preserves comment lines (starting with '#') unchanged.
"""
from pathlib import Path
import re
import argparse
import sys
import math


def process_file(input_path: Path, out_inf: Path, out_std: Path, out_2fac: Path):
    # regex patterns to capture values
    re_TOA_inf = re.compile(r"-TOA_inf\s+([^\s]+)")
    re_TOA_inf_err = re.compile(r"-TOA_inf_err\s+([^\s]+)")
    re_TOA = re.compile(r"-TOA\s+([^\s]+)")
    re_TOA_err = re.compile(r"-TOA_err\s+([^\s]+)")
    re_pp_dm = re.compile(r"-pp_dm\s+([^\s]+)")
    re_pp_dme = re.compile(r"-pp_dme\s+([^\s]+)")
    re_nu_DM = re.compile(r"-nu_DM\s+([^\s]+)")

    inf_count = 0
    std_count = 0
    twofac_count = 0

    with input_path.open('r', encoding='utf-8', errors='replace') as fh_in, \
         out_inf.open('w', encoding='utf-8') as fh_inf, \
         out_std.open('w', encoding='utf-8') as fh_std, \
         out_2fac.open('w', encoding='utf-8') as fh_2fac:
        # write required header lines to both outputs
        fh_inf.write('FORMAT 1\n')
        fh_inf.write('MODE 1\n')
        fh_std.write('FORMAT 1\n')
        fh_std.write('MODE 1\n')
        fh_2fac.write('FORMAT 1\n')
        fh_2fac.write('MODE 1\n')

        for raw in fh_in:
            line = raw.rstrip('\n')
            if not line.strip():
                # preserve blank lines
                fh_inf.write('\n')
                fh_std.write('\n')
                fh_2fac.write('\n')
                continue

            # preserve commented lines as-is
            if line.lstrip().startswith('#'):
                fh_inf.write(line + '\n')
                fh_std.write(line + '\n')
                fh_2fac.write(line + '\n')
                continue


            # original frequency is usually the second whitespace-separated token
            toks = line.split()
            if len(toks) >= 2:
                filename_tok = toks[0]
                orig_freq_tok = toks[1]
            else:
                # unexpected format: copy line to all outputs
                fh_inf.write(line + '\n')
                fh_std.write(line + '\n')
                fh_2fac.write(line + '\n')
                continue

            # extract values (if present)
            m_toa_inf = re_TOA_inf.search(line)
            m_toa_inf_err = re_TOA_inf_err.search(line)
            m_toa = re_TOA.search(line)
            m_toa_err = re_TOA_err.search(line)
            m_pp_dm = re_pp_dm.search(line)
            m_pp_dme = re_pp_dme.search(line)
            m_nu_dm = re_nu_DM.search(line)

            toa_inf_val = m_toa_inf.group(1) if m_toa_inf else None
            toa_inf_err_val = m_toa_inf_err.group(1) if m_toa_inf_err else None
            toa_val = m_toa.group(1) if m_toa else None
            toa_err_val = m_toa_err.group(1) if m_toa_err else None
            pp_dm_val = m_pp_dm.group(1) if m_pp_dm else None
            pp_dme_val = m_pp_dme.group(1) if m_pp_dme else None
            nu_dm_val = m_nu_dm.group(1) if m_nu_dm else None

            # Build inf-line: set positional frequency to 0.0, set -pp_dm and -pp_dme to 0.0,
            # replace -TOA and -TOA_err with TOA_inf values if available, and set -nu_DM to 0.0
            inf_line = line
            # replace positional frequency (second token) with 0.0 by rebuilding tokens
            toks_inf = toks.copy()
            toks_inf[1] = '0.0'
            # if TOA_inf is present, replace the positional TOA (third token) as well
            if toa_inf_val and len(toks_inf) >= 3:
                toks_inf[2] = toa_inf_val
                # if TOA_inf_err present, replace the positional TOA error (fourth token) as well
                if toa_inf_err_val and len(toks_inf) >= 4:
                    # format TOA_inf_err to 3 decimal places when possible
                    try:
                        toks_inf[3] = f"{float(toa_inf_err_val):.3f}"
                    except Exception:
                        # if conversion fails (odd formatting), keep raw token
                        toks_inf[3] = toa_inf_err_val
            inf_line = ' '.join(toks_inf)

            # if TOA_inf present, replace -TOA <...> and -TOA_err <...>
            if toa_inf_val:
                if re_TOA.search(inf_line):
                    inf_line = re_TOA.sub(f"-TOA {toa_inf_val}", inf_line)
                else:
                    # append -TOA if not present
                    inf_line += f" -TOA {toa_inf_val}"
            if toa_inf_err_val:
                if re_TOA_err.search(inf_line):
                    inf_line = re_TOA_err.sub(f"-TOA_err {toa_inf_err_val}", inf_line)
                else:
                    inf_line += f" -TOA_err {toa_inf_err_val}"

            # set pp_dm and pp_dme to 0.0 (if present replace, else append)
            if re_pp_dm.search(inf_line):
                inf_line = re_pp_dm.sub("-pp_dm 0.0", inf_line)
            else:
                inf_line += " -pp_dm 0.0"
            if re_pp_dme.search(inf_line):
                inf_line = re_pp_dme.sub("-pp_dme 0.0", inf_line)
            else:
                inf_line += " -pp_dme 0.0"

            # set -nu_DM to 0.0
            if re_nu_DM.search(inf_line):
                inf_line = re_nu_DM.sub("-nu_DM 0.0", inf_line)
            else:
                inf_line += " -nu_DM 0.0"

            fh_inf.write(inf_line + '\n')
            inf_count += 1

            # Build std-line: keep original positional frequency and pp_dm; make sure -TOA and -TOA_err use the standard TOA
            std_line = line
            # Ensure -TOA uses the non-inf TOA if available
            if toa_val:
                if re_TOA.search(std_line):
                    std_line = re_TOA.sub(f"-TOA {toa_val}", std_line)
                else:
                    std_line += f" -TOA {toa_val}"
            if toa_err_val:
                if re_TOA_err.search(std_line):
                    std_line = re_TOA_err.sub(f"-TOA_err {toa_err_val}", std_line)
                else:
                    std_line += f" -TOA_err {toa_err_val}"

            # ensure -pp_dm and -pp_dme exist (append if missing)
            if not re_pp_dm.search(std_line):
                if pp_dm_val is not None:
                    std_line += f" -pp_dm {pp_dm_val}"
            if not re_pp_dme.search(std_line):
                if pp_dme_val is not None:
                    std_line += f" -pp_dme {pp_dme_val}"

            # ensure -nu_DM exists
            if not re_nu_DM.search(std_line):
                if nu_dm_val is not None:
                    std_line += f" -nu_DM {nu_dm_val}"

            fh_std.write(std_line + '\n')
            std_count += 1

            # Build 2fac-line
            twofac_line = line
            toks_2fac = toks.copy()
            toks_2fac[1] = '0.0'
            if toa_inf_val and len(toks_2fac) >= 3:
                toks_2fac[2] = toa_inf_val
            twofac_line = ' '.join(toks_2fac)

            if toa_inf_val:
                if re_TOA.search(twofac_line):
                    twofac_line = re_TOA.sub(f"-TOA {toa_inf_val}", twofac_line)
                else:
                    twofac_line += f" -TOA {toa_inf_val}"

            if re_pp_dm.search(twofac_line):
                twofac_line = re_pp_dm.sub("-pp_dm 0.0", twofac_line)
            else:
                twofac_line += " -pp_dm 0.0"

            new_pp_dme_str = "0.000000000"
            if toa_inf_err_val and toa_err_val:
                try:
                    t_inf_err = float(toa_inf_err_val)
                    t_err = float(toa_err_val)
                    if t_inf_err**2 >= t_err**2:
                        new_pp_dme = 1e-6 * math.sqrt(t_inf_err**2 - t_err**2)
                        # new_pp_dme = math.sqrt(t_inf_err**2 - t_err**2)
                    else:
                        new_pp_dme = 0.0
                    new_pp_dme_str = f"{new_pp_dme:.9f}"
                except Exception:
                    pass

            if re_pp_dme.search(twofac_line):
                twofac_line = re_pp_dme.sub(f"-pp_dme {new_pp_dme_str}", twofac_line)
            else:
                twofac_line += f" -pp_dme {new_pp_dme_str}"

            fh_2fac.write(twofac_line + '\n')
            twofac_count += 1

    print(f'Wrote {inf_count} lines to {out_inf}')
    print(f'Wrote {std_count} lines to {out_std}')
    print(f'Wrote {twofac_count} lines to {out_2fac}')


def main(argv=None):
    p = argparse.ArgumentParser(description='Split a .tim into inf-TOA, standard TOA, and 2fac .tim files')
    p.add_argument('input', help='Input .tim file')
    p.add_argument('--out-inf', help='Output inf tim filename (default: <input>_inf.tim)')
    p.add_argument('--out-std', help='Output standard tim filename (default: <input>_std.tim)')
    p.add_argument('--out-2fac', help='Output 2fac tim filename (default: <input>_2fac.tim)')
    args = p.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.exists():
        print('Input file not found:', input_path)
        sys.exit(2)

    default_inf = input_path.with_name(input_path.stem + '_inf.tim')
    default_std = input_path.with_name(input_path.stem + '_std.tim')
    default_2fac = input_path.with_name(input_path.stem + '_2fac.tim')

    out_inf = Path(args.out_inf) if args.out_inf else default_inf
    out_std = Path(args.out_std) if args.out_std else default_std
    out_2fac = Path(args.out_2fac) if args.out_2fac else default_2fac

    process_file(input_path, out_inf, out_std, out_2fac)


if __name__ == '__main__':
    main()
