from policyengine_us.model_api import *


class dc_gac_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC General Assistance for Children (GAC) due to resources"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(c)(1)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
        "https://www.govinfo.gov/content/pkg/CFR-1999-title7-vol4/pdf/CFR-1999-title7-vol4-sec273-8.pdf#page=1",
        "https://www.govinfo.gov/content/pkg/PLAW-107publ171/pdf/PLAW-107publ171.pdf",
        "https://www.fns.usda.gov/snap/fy-2015-snap-resource-limit-memo",
        "https://www.ecfr.gov/current/title-7/section-271.2",
        "https://dhs.dc.gov/sites/default/files/2026-09/ESA%20SNAP%20Policy%20Manual_FY2026-9.24.26%20%281%29.pdf#page=182",
    )
    defined_for = StateCode.DC

    def formula_1999_04_20(spm_unit, period, parameters):
        # Only people aged 60 or older raised the limit before October 2002.
        return within_limit(spm_unit, period, 2_000)

    def formula_2002_10_01(spm_unit, period, parameters):
        # Pub. L. 107-171 §§ 4107 and 4405 extend the higher tier to disability.
        return child_resource_test(spm_unit, period, parameters, 2_000, 3_000)

    # Under 7 USC 2014(g)(1)(B), round down to $250 increments using the
    # June CPI-U series in gov.usda.snap.uprating. The higher tier first
    # increases in FY 2012 ($3,000 × 225.722 / 208.352 = $3,250.11).
    def formula_2011_10_01(spm_unit, period, parameters):
        return child_resource_test(spm_unit, period, parameters, 2_000, 3_250)

    # FY 2015 is the first standard increase ($2,000 × 238.343 / 208.352).
    def formula_2014_10_01(spm_unit, period, parameters):
        return child_resource_test(spm_unit, period, parameters, 2_250, 3_250)

    def formula_2015_10_01(spm_unit, period, parameters):
        limit = parameters(period).gov.usda.snap.asset_test.limit
        return child_resource_test(
            spm_unit, period, parameters, limit.standard, limit.elderly_disabled
        )


# A child on SSI is outside the unit, so SSI in another month can't raise the
# limit. A veteran's surviving child needs a permanent disability as well
# (7 CFR 271.2), and is_disabled stands in for it.
NOT_BY_ITSELF = {"receives_ssi", "ssi", "is_surviving_child_of_disabled_veteran"}


def child_resource_test(spm_unit, period, parameters, standard, higher):
    person = spm_unit.members
    children = person("dc_gac_eligible_child", period)
    year = period.this_year
    survivor = person("is_surviving_child_of_disabled_veteran", year)
    disabled = survivor & person("is_disabled", year)
    for program in parameters(year).gov.usda.disabled_programs:
        if program not in NOT_BY_ITSELF:
            disabled = disabled | (add(person, year, [program]) > 0)
    limit = where(spm_unit.any(children & disabled), higher, standard)
    return within_limit(spm_unit, period, limit)


def within_limit(spm_unit, period, limit):
    resources = spm_unit("dc_gac_countable_resources", period)
    return np.round(resources.astype(np.float64), 2) <= limit
