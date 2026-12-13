from policyengine_us.model_api import *


class ss_pia(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Primary Insurance Amount (PIA)"
    documentation = "Primary Insurance Amount for Social Security benefits"
    unit = USD
    reference = (
        "https://www.ssa.gov/OACT/COLA/piaformula.html",
        "https://www.law.cornell.edu/uscode/text/42/415#a_1",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec415.htm",
    )

    def formula(person, period, parameters):
        aime = person("ss_aime", period)

        p = parameters(period).gov.ssa.social_security.pia

        # Calculate PIA using the marginal rate scale, less any WEP reduction
        pia = p.formula_factors.calc(aime) - person("ss_wep_reduction", period)

        # SSA rounds down to nearest 10 cents (dime)
        # Source: https://www.ssa.gov/OACT/ProgData/retirebenefit1.html
        return np.floor(pia * 10) / 10
