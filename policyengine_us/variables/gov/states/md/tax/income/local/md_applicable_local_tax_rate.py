from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md._md_county_str import md_county_str


def lowest_marginal_rate(scale):
    """The lowest rate a schedule imposes, or zero if it imposes none.

    Two kinds of bracket are left out. The parameters use a zero rate where a
    bracket has no rate set, as in every Montgomery County bracket before
    2027, and an infinite threshold where a bracket isn't in use.
    """
    return min(
        (
            rate
            for threshold, rate in zip(scale.thresholds, scale.rates)
            if rate > 0 and np.isfinite(threshold)
        ),
        default=0,
    )


class md_applicable_local_tax_rate(Variable):
    value_type = float
    entity = TaxUnit
    label = "MD applicable local income tax rate"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-704&enactments=false",
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=26",
    )

    def formula(tax_unit, period, parameters):
        county = md_county_str(tax_unit.household, period)

        # Guard against non-MD counties in microsimulation:
        # defined_for masks results but doesn't prevent formula execution.
        in_md = tax_unit.household("state_code_str", period) == "MD"
        # gov.local.md.flat_rate has keys for Maryland counties only.
        safe_county = where(in_md, county, "ALLEGANY_COUNTY_MD")

        p = parameters(period).gov.local.md
        flat_rate = p.flat_rate[safe_county]

        # Anne Arundel County imposes its tax on a marginal-rate basis, so
        # § 10-704(a)(2)(i) applies its lowest marginal rate.
        is_anne_arundel = county == "ANNE_ARUNDEL_COUNTY_MD"
        anne_arundel_rate = lowest_marginal_rate(
            p.anne_arundel_county.tax.income.single
        )

        # Frederick County applies a fixed rate by bracket, so the rate
        # applicable to the taxpayer's income level and filing status
        # applies.
        is_frederick = county == "FREDERICK_COUNTY_MD"
        frederick_rate = tax_unit("md_frederick_county_tax_rate", period)

        # Montgomery County moved from a flat rate to marginal rates, so
        # § 10-704(a)(2)(i) applies its lowest marginal rate once the graduated
        # schedule has nonzero rates.
        montgomery = p.montgomery_county.tax.income.rates
        is_graduated_montgomery = (county == "MONTGOMERY_COUNTY_MD") & any(
            montgomery.rates
        )

        rate = select(
            [is_anne_arundel, is_frederick, is_graduated_montgomery],
            [anne_arundel_rate, frederick_rate, lowest_marginal_rate(montgomery)],
            default=flat_rate,
        )
        return rate * in_md
