from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import (
    railroad_benefits_after_one_time_exclusions,
    railroad_benefits_entered,
)


class dc_ccsp_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Railroad benefits counted by the DC Child Care Subsidy Program"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=13",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title45/html/USCODE-2023-title45-chap9-subchapIV-sec231a.htm",
    )
    documentation = (
        "Railroad benefits after deducting permanent disability payments in "
        "railroad_disability_benefits and nonrecurrent payments, which are the "
        "larger of dc_ccsp_nonrecurrent_railroad_benefits and the reported lump "
        "sums. Project only the recurring share when gross benefits are inferred "
        "from an earlier year."
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        def countable(prior_year_components=()):
            # An award can be reported in DC's own input, in the shared lump-sum
            # inputs or in both. Deduct the larger report.
            return min_(
                railroad_benefits_after_one_time_exclusions(
                    person,
                    period,
                    "dc_ccsp_nonrecurrent_railroad_benefits",
                    prior_year_components=prior_year_components,
                ),
                railroad_benefits_after_one_time_exclusions(
                    person,
                    period,
                    "railroad_benefits_retroactive_lump_sum",
                    "railroad_benefits_nonretroactive_lump_sum",
                    prior_year_components=prior_year_components,
                ),
            )

        regular = countable()
        after_disability = countable(("railroad_disability_benefits",))
        entered = has_input_for_period(
            person.simulation, "railroad_disability_benefits", period
        )
        if not (entered or railroad_benefits_entered(person, period)):
            return after_disability
        # When only the gross amount is entered for this year, this is the
        # disability amount carried forward from an earlier year.
        disability = max_(person("railroad_disability_benefits", period), 0)
        after_reported = max_(regular - disability, 0)
        if entered:
            # This year's amount replaces the share projected with the gross. Core
            # stores a blank as $0 once anyone in the simulation enters an amount
            # for the year, so $0 keeps the projected share.
            return where(disability > 0, after_reported, after_disability)
        # Deduct the larger of this amount and the share projected with the gross.
        return min_(after_disability, after_reported)
