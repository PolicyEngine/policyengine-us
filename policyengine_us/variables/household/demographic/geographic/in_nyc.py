from policyengine_us.model_api import *


class in_nyc(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "Is in NYC"

    def formula(household, period, parameters):
        state = household("state_code", period)
        raw_place = np.asarray(household("place_fips", period)).astype(str)
        # Normalize 5-digit and 7-digit GEOID place codes (e.g. "3651000" -> "51000"),
        # treating missing/sentinel values ("", "0", "00000", "0000000", "nan", "None") as blank.
        norm_places = []
        for v in raw_place.tolist():
            s = v.strip()
            if (
                not s
                or s.lower() in ("nan", "none", "<na>", "unknown")
                or set(s) == {"0"}
            ):
                norm_places.append("")
            elif len(s) == 7 and s.isdigit():
                norm_places.append(s[2:] if s[:2] == "36" else s)
            else:
                norm_places.append(s)
        place = np.array(norm_places, dtype=object)
        # Canonical Census place condition for New York City (state 36, place 51000).
        in_nyc_place = (state == StateCode.NY) & (place == "51000")
        # Legacy datasets that store county_fips without block_geoid/place_fips
        # still identify NYC by its five coterminous borough counties.
        raw_block = np.asarray(household("block_geoid", period)).astype(str)
        norm_blocks = [
            ""
            if (
                not (bs := b.strip())
                or bs.lower() in ("nan", "none", "<na>", "unknown")
            )
            else bs
            for b in raw_block.tolist()
        ]
        block = np.array(norm_blocks, dtype=object)
        no_block_or_place = (block == "") & (place == "")
        if not no_block_or_place.any():
            return in_nyc_place
        raw_fips = np.asarray(household("county_fips", period)).astype(str)
        state_fips = np.asarray(household("state_fips", period), dtype=np.int64)
        norm_county_fips = []
        for v, sf in zip(raw_fips.tolist(), state_fips.tolist()):
            s = v.strip()
            if "." in s:
                lead, _, frac = s.partition(".")
                if lead.isascii() and lead.isdigit() and frac and set(frac) == {"0"}:
                    s = lead
            if s.isdigit() and 0 < len(s) <= 3 and int(s) > 0 and sf > 0:
                norm_county_fips.append(f"{int(sf):02d}{int(s):03d}")
            elif s.isdigit():
                norm_county_fips.append(s.zfill(5))
            else:
                norm_county_fips.append(s)
        county_fips = np.array(norm_county_fips, dtype=object)
        in_nyc_county = np.isin(
            county_fips,
            ["36005", "36047", "36061", "36081", "36085"],
        )
        return where(no_block_or_place, in_nyc_county, in_nyc_place)
