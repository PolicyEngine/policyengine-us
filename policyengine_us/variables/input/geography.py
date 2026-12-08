from policyengine_us.model_api import *
from policyengine_core.parameters import homogenize_parameter_structures
from policyengine_core.simulations import Simulation
from policyengine_us.variables.household.demographic.geographic.state_name import (
    StateName,
)
from policyengine_us.parameters.gov.hhs.medicaid.geography import (
    medicaid_rating_areas,
    second_lowest_silver_plan_cost,
)
from policyengine_us.tools.geography.block_resolver import (
    OUTLYING_TERRITORY_STATE_FIPS,
    county_enum_to_fips,
    lookup_blocks,
    resolve_block_geoid,
)
import warnings

warnings.filterwarnings("ignore")

label = "Geography"


class state_name(Variable):
    value_type = Enum
    possible_values = StateName
    default_value = StateName.CA
    entity = Household
    label = "State"
    definition_period = YEAR

    def formula(household, period, parameters):
        fips = np.asarray(household("state_fips", period), dtype=np.int64)
        fips_to_state = {
            1: StateName.AL,
            2: StateName.AK,
            4: StateName.AZ,
            5: StateName.AR,
            6: StateName.CA,
            8: StateName.CO,
            9: StateName.CT,
            10: StateName.DE,
            11: StateName.DC,
            12: StateName.FL,
            13: StateName.GA,
            15: StateName.HI,
            16: StateName.ID,
            17: StateName.IL,
            18: StateName.IN,
            19: StateName.IA,
            20: StateName.KS,
            21: StateName.KY,
            22: StateName.LA,
            23: StateName.ME,
            24: StateName.MD,
            25: StateName.MA,
            26: StateName.MI,
            27: StateName.MN,
            28: StateName.MS,
            29: StateName.MO,
            30: StateName.MT,
            31: StateName.NE,
            32: StateName.NV,
            33: StateName.NH,
            34: StateName.NJ,
            35: StateName.NM,
            36: StateName.NY,
            37: StateName.NC,
            38: StateName.ND,
            39: StateName.OH,
            40: StateName.OK,
            41: StateName.OR,
            42: StateName.PA,
            44: StateName.RI,
            45: StateName.SC,
            46: StateName.SD,
            47: StateName.TN,
            48: StateName.TX,
            49: StateName.UT,
            50: StateName.VT,
            51: StateName.VA,
            53: StateName.WA,
            54: StateName.WV,
            55: StateName.WI,
            56: StateName.WY,
            66: StateName.GU,
            69: StateName.MP,
            70: StateName.PW,
            72: StateName.PR,
            78: StateName.VI,
        }
        mapped = [fips_to_state.get(int(v)) for v in fips.tolist()]
        if any(m is None for m in mapped):
            from microcosm.geo.countries.us import MILITARY_POSTAL_STATE_NAMES
            from policyengine_us.tools.period_branch import _input_keys

            simulation = household.simulation
            input_keys = _input_keys(simulation)
            visible_branches = simulation._get_visible_branch_names()
            alias_holders = [
                (alias, simulation.get_holder(alias))
                for alias in ("state_name", "state_code", "state_code_str")
                if alias in simulation.tax_benefit_system.variables
            ]
            all_kps = set()
            for _, ah in alias_holders:
                all_kps.update(ah.get_known_periods())
            cand_kps = sorted(
                (kp for kp in all_kps if kp.start <= period.start),
                key=lambda kp: kp.start,
                reverse=True,
            )
            for kp in cand_kps:
                if not any(m is None for m in mapped):
                    break
                for alias_name, ah in alias_holders:
                    h_is_input = getattr(ah, "_is_input", None)
                    arr = None
                    for vb in visible_branches:
                        cand = ah._get_array_from_storage(kp, vb)
                        if cand is None:
                            continue
                        if (alias_name, vb, kp) in input_keys and (
                            h_is_input is None or h_is_input(kp, vb)
                        ):
                            arr = cand
                        break
                    if arr is None:
                        continue
                    vals = (
                        arr.decode_to_str().tolist()
                        if hasattr(arr, "decode_to_str")
                        else np.asarray(arr).tolist()
                    )
                    for idx, cur_m in enumerate(mapped):
                        if cur_m is not None or idx >= len(vals) or vals[idx] is None:
                            continue
                        raw_v = vals[idx]
                        code_s = (
                            (
                                raw_v.decode("utf-8")
                                if isinstance(raw_v, bytes)
                                else str(raw_v)
                            )
                            .strip()
                            .upper()
                        )
                        mil_code = MILITARY_POSTAL_STATE_NAMES.get(code_s)
                        if mil_code is not None and mil_code in StateName._member_map_:
                            mapped[idx] = StateName[mil_code]
            mapped = [StateName.CA if m is None else m for m in mapped]
        return np.array(mapped, dtype=object)


class medicaid_rating_area(Variable):
    value_type = int
    entity = Household
    label = "Medicaid rating area"
    definition_period = YEAR
    hidden_input = True

    def formula(household, period, parameters):
        three_digit_zip_code = household("three_digit_zip_code", period)
        county = household("county_str", period)
        # Try a lookup on county, fill missing values with a lookup on three-digit zip code, fill missing with 1.
        df = pd.DataFrame(
            {
                "location": county,
            }
        )
        df_matched = pd.merge(
            df,
            medicaid_rating_areas,
            how="left",
            left_on="location",
            right_on="location",
        )
        county_lookup_failed = df_matched.rating_area.isna()
        df_matched.location[county_lookup_failed] = three_digit_zip_code[
            county_lookup_failed
        ]
        df_matched = pd.merge(
            df_matched,
            medicaid_rating_areas,
            how="left",
            left_on="location",
            right_on="location",
        )
        df_matched["rating_area"] = df_matched["rating_area_x"].fillna(
            df_matched["rating_area_y"]
        )
        return df_matched["rating_area"].fillna(1)


def _block_prefix_str(block_geoid: np.ndarray, *, length: int) -> np.ndarray:
    """Extract a fixed-width numeric prefix from 15-digit block_geoid strings."""
    arr = np.asarray(block_geoid)
    out = np.empty(len(arr), dtype=object)
    for i, raw in enumerate(arr.tolist()):
        text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        text = text.strip()
        out[i] = text[:length] if len(text) == 15 and text.isdigit() else ""
    return out.astype(str)


class county_fips(Variable):
    value_type = str
    label = "County FIPS code"
    entity = Household
    definition_period = YEAR
    documentation = (
        "5-digit County FIPS code. Derived deterministically from "
        "block_geoid[:5] when block_geoid is set, or from an explicitly "
        "supplied county enum input."
    )

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        from_block = _block_prefix_str(block, length=5)
        missing = from_block == ""
        if not missing.any():
            return from_block
        # If county was explicitly supplied as an input (e.g. via set_input
        # without preprocess_situation or a legacy dataset storing county),
        # reverse-map it to county_fips so #10931 stays closed without cycles
        # and without treating calculated caches as inputs.
        from policyengine_us.tools.geography.block_resolver import (
            OUTLYING_TERRITORY_STATE_FIPS,
            _county_lookup_tables,
        )
        from policyengine_us.tools.period_branch import _input_keys

        simulation = household.simulation
        input_keys = _input_keys(simulation)
        cur_sf = np.asarray(household("state_fips", period), dtype=np.int64)
        visible_branches = simulation._get_visible_branch_names()

        cf_holder = simulation.get_holder("county_fips")
        sf_holder = simulation.get_holder("state_fips")
        county_holder = (
            simulation.get_holder("county")
            if "county" in simulation.tax_benefit_system.variables
            else None
        )
        county_str_holder = (
            simulation.get_holder("county_str")
            if "county_str" in simulation.tax_benefit_system.variables
            else None
        )

        def _stored_holder_input(holder, var_name, target_period):
            if holder is None:
                return None
            is_input_fn = getattr(holder, "_is_input", None)
            for branch in visible_branches:
                arr = holder._get_array_from_storage(target_period, branch)
                if arr is None:
                    continue
                if (var_name, branch, target_period) in input_keys and (
                    is_input_fn is None or is_input_fn(target_period, branch)
                ):
                    return arr
                break
            return None

        name_to_fips = None
        value_to_fips = None

        def _county_str_to_fips_array(arr):
            nonlocal name_to_fips, value_to_fips
            if name_to_fips is None or value_to_fips is None:
                name_to_fips, value_to_fips, _ = _county_lookup_tables()
            out_cs = []
            for raw in np.asarray(arr).tolist():
                if raw is None:
                    out_cs.append("")
                    continue
                text = (
                    (raw.decode("utf-8") if isinstance(raw, bytes) else str(raw))
                    .strip()
                    .upper()
                )
                out_cs.append(
                    str(name_to_fips.get(text) or value_to_fips.get(text) or "")
                )
            return np.array(out_cs, dtype=str)

        # 1. Check ALL explicit current-period county inputs (county enum and
        #    county_str) BEFORE carrying forward any prior-period values so an
        #    explicit current county_str always beats a prior-year county enum.
        county_vals_now = _stored_holder_input(county_holder, "county", period)
        if county_vals_now is not None:
            from_county = county_enum_to_fips(np.asarray(county_vals_now))
            from_block = where(missing, from_county, from_block)
            missing = from_block == ""
            if not missing.any():
                return from_block

        cs_vals_now = _stored_holder_input(county_str_holder, "county_str", period)
        if cs_vals_now is not None:
            from_cs = _county_str_to_fips_array(cs_vals_now)
            from_block = where(missing, from_cs, from_block)
            missing = from_block == ""
            if not missing.any():
                return from_block

        # 2. Carry forward the most recent prior-period explicit county input
        #    (county_fips, county, or county_str) across the UNION of known
        #    state/county periods, blocking any row whose state_fips changed in
        #    an intervening year (even if that intervening year has no county).
        prior_period_sources = set(cf_holder.get_known_periods()) | set(
            sf_holder.get_known_periods()
        )
        for state_alias in ("state_code", "state_name", "state_code_str"):
            if state_alias in simulation.tax_benefit_system.variables:
                prior_period_sources |= set(
                    simulation.get_holder(state_alias).get_known_periods()
                )
        if simulation.is_over_dataset:
            if county_holder is not None:
                prior_period_sources |= set(county_holder.get_known_periods())
            if county_str_holder is not None:
                prior_period_sources |= set(county_str_holder.get_known_periods())
        prior_periods = sorted(
            (kp for kp in prior_period_sources if kp.start < period.start),
            key=lambda kp: (kp.start, kp.stop, str(kp)),
            reverse=True,
        )
        if prior_periods:
            blocked_rows: set[int] = set()
            inferred_slots = getattr(simulation, "_inferred_geo_slots", None) or {}
            for kp in prior_periods:
                kp_sf = np.asarray(household("state_fips", kp), dtype=np.int64)
                for idx in np.flatnonzero(missing).tolist():
                    if idx in blocked_rows:
                        continue
                    kp_sf_i = int(kp_sf[idx]) if idx < len(kp_sf) else -1
                    if kp_sf_i != int(cur_sf[idx]):
                        blocked_rows.add(idx)

                kp_y = str(kp.start.year)
                kp_inferred = inferred_slots.get(kp_y, set())
                cf_arr = _stored_holder_input(cf_holder, "county_fips", kp)
                if cf_arr is not None:
                    cf_list = np.asarray(cf_arr).tolist()
                    updated = from_block.tolist()
                    any_set = False
                    for idx in np.flatnonzero(missing).tolist():
                        if idx in blocked_rows or idx >= len(cf_list):
                            continue
                        sf_i = int(cur_sf[idx])
                        raw = cf_list[idx]
                        if raw is None:
                            if (
                                idx not in kp_inferred
                                and sf_i in OUTLYING_TERRITORY_STATE_FIPS
                            ):
                                blocked_rows.add(idx)
                            continue
                        text = (
                            raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                        ).strip()
                        if not text:
                            if (
                                idx not in kp_inferred
                                and sf_i in OUTLYING_TERRITORY_STATE_FIPS
                            ):
                                blocked_rows.add(idx)
                            continue
                        if "." in text:
                            lead, _, frac = text.partition(".")
                            if (
                                lead.isascii()
                                and lead.isdigit()
                                and frac
                                and set(frac) == {"0"}
                            ):
                                text = lead
                        if (
                            len(text) == 4
                            and text.isascii()
                            and text.isdigit()
                            and text[0] != "0"
                        ):
                            text = f"0{text}"
                        if (
                            len(text) == 5
                            and text.isascii()
                            and text.isdigit()
                            and int(text[:2]) == sf_i
                        ):
                            updated[idx] = text
                            any_set = True
                        elif (
                            1 <= len(text) <= 3
                            and text.isascii()
                            and text.isdigit()
                            and int(text) > 0
                            and 1 <= sf_i <= 99
                        ):
                            updated[idx] = f"{sf_i:02d}{int(text):03d}"
                            any_set = True
                    if any_set:
                        from_block = np.array(updated, dtype=str)
                        missing = from_block == ""
                        if not missing.any():
                            return from_block

                if simulation.is_over_dataset and missing.any():
                    county_vals = _stored_holder_input(county_holder, "county", kp)
                    if county_vals is not None:
                        from_county = county_enum_to_fips(np.asarray(county_vals))
                        same_state = np.array(
                            [
                                idx not in blocked_rows
                                and len(cf) == 5
                                and cf.isdigit()
                                and int(cf[:2]) == int(sf_i)
                                for idx, (cf, sf_i) in enumerate(
                                    zip(from_county.tolist(), cur_sf.tolist())
                                )
                            ],
                            dtype=bool,
                        )
                        from_block = where(
                            missing & same_state, from_county, from_block
                        )
                        missing = from_block == ""
                        if not missing.any():
                            return from_block

                if simulation.is_over_dataset and missing.any():
                    cs_vals = _stored_holder_input(county_str_holder, "county_str", kp)
                    if cs_vals is not None:
                        from_cs = _county_str_to_fips_array(cs_vals)
                        same_state = np.array(
                            [
                                idx not in blocked_rows
                                and len(cf) == 5
                                and cf.isdigit()
                                and int(cf[:2]) == int(sf_i)
                                for idx, (cf, sf_i) in enumerate(
                                    zip(from_cs.tolist(), cur_sf.tolist())
                                )
                            ],
                            dtype=bool,
                        )
                        from_block = where(missing & same_state, from_cs, from_block)
                        missing = from_block == ""
                        if not missing.any():
                            return from_block
        # Final deterministic fallback (e.g. legacy datasets storing only
        # state_fips without block_geoid or county_fips): first populated
        # block's county_fips for each state in the 50-state+DC+PR spine.
        state_fips_arr = cur_sf
        fallback = from_block.copy()
        for sf in np.unique(state_fips_arr[missing]).tolist():
            if sf in OUTLYING_TERRITORY_STATE_FIPS or sf <= 0:
                continue
            try:
                cf = resolve_block_geoid({"state_fips": int(sf)}).county_fips
            except ValueError:
                continue
            fallback = where(missing & (state_fips_arr == sf), cf, fallback)
        return fallback


class state_fips(Variable):
    value_type = int
    label = "State FIPS code"
    entity = Household
    definition_period = YEAR
    documentation = (
        "2-digit State FIPS code. Derived from int(block_geoid[:2]) when "
        "block_geoid is set; defaults to 6 (California)."
    )
    default_value = 6

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        prefix = _block_prefix_str(block, length=2)
        out = np.array(
            [int(p) if p else 0 for p in prefix.tolist()],
            dtype=np.int64,
        )
        missing = out == 0
        if missing.any():
            # If block_geoid is absent (e.g. outlying territory such as Guam 66,
            # MP 69, PR 72, VI 78, or a legacy dataset without block_geoid),
            # resolve each missing row from the most recent explicit state or
            # county input (state_fips, state aliases, county_fips, county,
            # county_str) at or before this period before defaulting to CA.
            simulation = household.simulation
            from microcosm.geo.countries.us import (
                MILITARY_POSTAL_STATE_NAMES,
                STATE_FULL_NAME_TO_FIPS,
            )
            from policyengine_us.tools.geography.block_resolver import (
                STATE_CODE_TO_FIPS,
                STATE_FIPS_TO_CODE,
                _county_lookup_tables,
                county_enum_to_fips,
            )
            from policyengine_us.tools.period_branch import _input_keys

            sf_holder = simulation.get_holder("state_fips")
            cf_holder = simulation.get_holder("county_fips")
            c_holder = (
                simulation.get_holder("county")
                if "county" in simulation.tax_benefit_system.variables
                else None
            )
            cs_holder = (
                simulation.get_holder("county_str")
                if "county_str" in simulation.tax_benefit_system.variables
                else None
            )
            alias_holders = [
                (alias, simulation.get_holder(alias))
                for alias in ("state_code", "state_name", "state_code_str")
                if alias in simulation.tax_benefit_system.variables
            ]
            sf_input_keys = _input_keys(simulation)
            visible_branches = simulation._get_visible_branch_names()

            def _stored_explicit_input(holder, var_name: str, kp):
                if holder is None:
                    return None
                h_is_input = getattr(holder, "_is_input", None)
                for vb in visible_branches:
                    cand = holder._get_array_from_storage(kp, vb)
                    if cand is None:
                        continue
                    if (var_name, vb, kp) in sf_input_keys and (
                        h_is_input is None or h_is_input(kp, vb)
                    ):
                        return cand
                    break
                return None

            all_kp_sources = list(sf_holder.get_known_periods()) + list(
                cf_holder.get_known_periods()
            )
            if c_holder is not None:
                all_kp_sources.extend(c_holder.get_known_periods())
            if cs_holder is not None:
                all_kp_sources.extend(cs_holder.get_known_periods())
            for _, ah in alias_holders:
                all_kp_sources.extend(ah.get_known_periods())
            candidate_periods = sorted(
                {kp for kp in all_kp_sources if kp.start <= period.start},
                key=lambda kp: kp.start,
                reverse=True,
            )
            name_to_fips_sf: dict[str, str] | None = None
            value_to_fips_sf: dict[str, str] | None = None
            for kp in candidate_periods:
                if kp.start < period.start:
                    sf_arr = _stored_explicit_input(sf_holder, "state_fips", kp)
                    if sf_arr is not None:
                        sf_list = np.asarray(sf_arr).tolist()
                        for idx in np.flatnonzero(missing).tolist():
                            if idx < len(sf_list):
                                sf_val = int(sf_list[idx])
                                if sf_val in STATE_FIPS_TO_CODE:
                                    out[idx] = sf_val
                        missing = out == 0
                        if not missing.any():
                            break
                for alias_name, ah in alias_holders:
                    sa_arr = _stored_explicit_input(ah, alias_name, kp)
                    if sa_arr is None:
                        continue
                    sa_vals = (
                        sa_arr.decode_to_str().tolist()
                        if hasattr(sa_arr, "decode_to_str")
                        else np.asarray(sa_arr).tolist()
                    )
                    null_sa_rows = (
                        getattr(simulation, "_dataset_null_enum_rows", None) or {}
                    ).get((alias_name, str(kp.start.year)), ())
                    for idx in np.flatnonzero(missing).tolist():
                        if (
                            idx >= len(sa_vals)
                            or sa_vals[idx] is None
                            or idx in null_sa_rows
                        ):
                            continue
                        raw_sa = sa_vals[idx]
                        code_s = (
                            (
                                raw_sa.decode("utf-8")
                                if isinstance(raw_sa, bytes)
                                else str(raw_sa)
                            )
                            .strip()
                            .upper()
                        )
                        sf_val = STATE_CODE_TO_FIPS.get(
                            code_s
                        ) or STATE_FULL_NAME_TO_FIPS.get(code_s)
                        if sf_val is not None:
                            out[idx] = sf_val
                        elif code_s in MILITARY_POSTAL_STATE_NAMES:
                            out[idx] = -1
                    missing = out == 0
                    if not missing.any():
                        break
                if not missing.any():
                    break
                cf_arr = _stored_explicit_input(cf_holder, "county_fips", kp)
                if cf_arr is not None:
                    cf_list = np.asarray(cf_arr).tolist()
                    for idx in np.flatnonzero(missing).tolist():
                        if idx >= len(cf_list) or cf_list[idx] is None:
                            continue
                        raw = cf_list[idx]
                        text = (
                            raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                        ).strip()
                        if "." in text:
                            lead, _, frac = text.partition(".")
                            if (
                                lead.isascii()
                                and lead.isdigit()
                                and frac
                                and set(frac) == {"0"}
                            ):
                                text = lead
                        if (
                            len(text) == 4
                            and text.isascii()
                            and text.isdigit()
                            and text[0] != "0"
                        ):
                            text = f"0{text}"
                        if len(text) == 5 and text.isascii() and text.isdigit():
                            sf_val = int(text[:2])
                            if sf_val in STATE_FIPS_TO_CODE:
                                out[idx] = sf_val
                    missing = out == 0
                    if not missing.any():
                        break
                c_arr = _stored_explicit_input(c_holder, "county", kp)
                if c_arr is not None:
                    c_fips = county_enum_to_fips(np.asarray(c_arr)).tolist()
                    for idx in np.flatnonzero(missing).tolist():
                        if idx >= len(c_fips):
                            continue
                        cf_s = str(c_fips[idx])
                        if len(cf_s) == 5 and cf_s.isascii() and cf_s.isdigit():
                            sf_val = int(cf_s[:2])
                            if sf_val in STATE_FIPS_TO_CODE:
                                out[idx] = sf_val
                    missing = out == 0
                    if not missing.any():
                        break
                cs_arr = _stored_explicit_input(cs_holder, "county_str", kp)
                if cs_arr is not None:
                    if name_to_fips_sf is None or value_to_fips_sf is None:
                        name_to_fips_sf, value_to_fips_sf, _ = _county_lookup_tables()
                    cs_list = np.asarray(cs_arr).tolist()
                    for idx in np.flatnonzero(missing).tolist():
                        if idx >= len(cs_list) or cs_list[idx] is None:
                            continue
                        raw_cs = cs_list[idx]
                        cs_s = (
                            (
                                raw_cs.decode("utf-8")
                                if isinstance(raw_cs, bytes)
                                else str(raw_cs)
                            )
                            .strip()
                            .upper()
                        )
                        cf_s = name_to_fips_sf.get(cs_s) or value_to_fips_sf.get(cs_s)
                        if (
                            cf_s
                            and len(cf_s) == 5
                            and cf_s.isascii()
                            and cf_s.isdigit()
                        ):
                            sf_val = int(cf_s[:2])
                            if sf_val in STATE_FIPS_TO_CODE:
                                out[idx] = sf_val
                    missing = out == 0
                    if not missing.any():
                        break
        out = where(out == 0, 6, out)
        out = where(out < 0, 0, out)
        return out


class congressional_district_geoid(Variable):
    value_type = int
    label = "Congressional district GEOID"
    entity = Household
    definition_period = YEAR
    documentation = """Congressional district geographic identifier stored as an integer.
    
    Format: SSDD where SS is the 2-digit state FIPS code and DD is the 2-digit district number.
    
    Examples:
    - Alabama (FIPS 01) district 01 is stored as 101
    - Alabama (FIPS 01) district 07 is stored as 107  
    - North Carolina (FIPS 37) district 01 is stored as 3701
    - California (FIPS 06) district 52 is stored as 652
    
    To extract components:
    - State FIPS: geoid // 100
    - District number: geoid % 100
    
    Note: Leading zeros are not preserved in the integer storage (e.g., 0101 becomes 101),
    but the value remains unique and unambiguous since the format is always interpreted as SSDD."""
    default_value = 0

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return lookup_blocks(block).congressional_district_geoid


class sldu(Variable):
    value_type = str
    label = "State Legislative District Upper"
    entity = Household
    definition_period = YEAR
    documentation = """State Legislative District Upper (State Senate district).

    This is a 3-character code from the Census Bureau's Block Assignment Files.
    Examples: "001", "002", "030".

    Empty string indicates the district is not assigned or unknown.

    Used for state-level policy analysis by state senate district."""
    default_value = ""

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return lookup_blocks(block).sldu


class sldl(Variable):
    value_type = str
    label = "State Legislative District Lower"
    entity = Household
    definition_period = YEAR
    documentation = """State Legislative District Lower (State Assembly/House district).

    This is a 3-character code from the Census Bureau's Block Assignment Files.
    Examples: "001", "002", "105".

    Empty string indicates the district is not assigned or unknown.
    Some states (e.g., Nebraska) have unicameral legislatures and lack SLDL.

    Used for state-level policy analysis by state assembly/house district."""
    default_value = ""

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return lookup_blocks(block).sldl


class block_geoid(Variable):
    value_type = str
    label = "Census Block GEOID"
    entity = Household
    definition_period = YEAR
    documentation = """15-digit Census Block Geographic Identifier.

    Format: SSCCCTTTTTTBBBB where:
    - SS = State FIPS (2 digits)
    - CCC = County FIPS (3 digits)
    - TTTTTT = Tract (6 digits)
    - BBBB = Block (4 digits)

    Example: "360610001001000" is a block in New York County (Manhattan), NY.

    All other geographic variables derive deterministically from block_geoid:
    - State FIPS: int(block_geoid[:2])
    - County FIPS: block_geoid[:5]
    - Tract GEOID: block_geoid[:11]
    - Place FIPS, CBSA, ZCTA, CD, SLDU, SLDL, PUMA, school district:
      from the packaged 2020 Census block spine.

    Empty string indicates the block is not assigned."""
    default_value = ""


class tract_geoid(Variable):
    value_type = str
    label = "Census Tract GEOID"
    entity = Household
    definition_period = YEAR
    documentation = """11-digit Census Tract Geographic Identifier.

    Format: SSCCCTTTTTT where:
    - SS = State FIPS (2 digits)
    - CCC = County FIPS (3 digits)
    - TTTTTT = Tract (6 digits)

    Example: "36061000100" is a tract in New York County, NY.

    Empty string indicates the tract is not assigned."""
    default_value = ""

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return _block_prefix_str(block, length=11)


class cbsa_code(Variable):
    value_type = str
    label = "Core-Based Statistical Area (CBSA) Code"
    entity = Household
    definition_period = YEAR
    documentation = """5-digit CBSA code identifying the metropolitan or micropolitan area.

    CBSAs are defined by the Office of Management and Budget (OMB) and include:
    - Metropolitan Statistical Areas (population >= 50,000)
    - Micropolitan Statistical Areas (population 10,000-49,999)

    Example: "35620" is the New York-Newark-Jersey City metro area.

    Empty string indicates rural area (not in any CBSA)."""
    default_value = ""

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return lookup_blocks(block).cbsa_code


class place_fips(Variable):
    value_type = str
    label = "Place FIPS Code"
    entity = Household
    definition_period = YEAR
    documentation = """5-digit Place FIPS code from Census Bureau.

    Places include incorporated places (cities, towns, villages) and
    Census Designated Places (CDPs) for unincorporated communities.

    Example: "51000" is New York City.

    Empty string indicates not in any Census place (unincorporated area)."""
    default_value = ""

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return lookup_blocks(block).place_fips


class vtd(Variable):
    value_type = str
    label = "Voting Tabulation District"
    entity = Household
    definition_period = YEAR
    documentation = """Voting Tabulation District (VTD) code from Census Bureau.

    VTDs are election precincts or similar voting districts used for
    tabulating Census data on voting-age population.

    Empty string indicates VTD is not assigned or unknown."""
    default_value = ""


class puma(Variable):
    value_type = str
    label = "Public Use Microdata Area (PUMA)"
    entity = Household
    definition_period = YEAR
    documentation = """5-digit Public Use Microdata Area code from Census Bureau.

    PUMAs are the smallest geographic unit for which the Census Bureau
    releases individual records in the American Community Survey (ACS)
    and decennial census public use microdata samples (PUMS).

    Each PUMA contains at least 100,000 people.

    Example: "03201" is a PUMA in New York State.

    Empty string indicates PUMA is not assigned."""
    default_value = ""

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return lookup_blocks(block).puma


class zcta(Variable):
    value_type = str
    label = "ZCTA (ZIP Code Tabulation Area)"
    entity = Household
    definition_period = YEAR
    documentation = """5-digit ZIP Code Tabulation Area from Census Bureau.

    ZCTAs are generalized areal representations of USPS ZIP Code service areas.
    They are built from Census blocks and do not precisely align with ZIP Codes,
    which are defined by mail delivery routes rather than geographic boundaries.

    Example: "10001" is a ZCTA in Manhattan, NY.

    Empty string indicates ZCTA is not assigned."""
    default_value = ""

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return lookup_blocks(block).zcta


class school_district(Variable):
    value_type = str
    label = "School district NCES LEAID"
    entity = Household
    definition_period = YEAR
    documentation = """7-digit NCES Local Education Agency ID (SSDDDDD) from Census 2020 Block Assignment Files.

    Prefers unified school district (SDUNI), falling back to elementary (SDELM)
    then secondary (SDSEC) in states with split districts.

    Empty string indicates no school district is assigned."""
    default_value = ""

    def formula(household, period, parameters):
        block = household("block_geoid", period)
        return lookup_blocks(block).school_district
