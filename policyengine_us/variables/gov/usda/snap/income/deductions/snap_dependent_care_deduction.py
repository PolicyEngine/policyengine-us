from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs


class snap_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP dependent care deduction"
    unit = USD
    documentation = (
        "Deduction from SNAP gross income for dependent care. "
        "Non-modeled provision: 7 CFR 273.9(d)(4) allows these costs "
        "only when necessary for a household member to search for, "
        "accept, or continue employment, comply with SNAP E&T, or "
        "attend training or education preparatory to employment; we "
        "do not track that condition at the moment, so all reported "
        "childcare and adult dependent care expenses flow into the "
        "deduction. Tennessee's modeled subsidy is applied in the month "
        "it is paid when only an annual child care bill is supplied. A "
        "supplied annual child care deduction amount is divided over the year."
    )
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(4)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(d)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
    )

    def formula(spm_unit, period, parameters):
        # Per 7 CFR 273.9(d)(4), deductible costs cover care of a child
        # under age 18 or an incapacitated person of any age.
        childcare = spm_unit("childcare_expenses", period)
        simulation = spm_unit.simulation
        year = period.this_year
        policy = parameters(year).gov
        if (
            not holds_dataset_inputs(simulation)
            and not policy.abolitions.child_care_subsidies
            and "tn_child_care_subsidies" in policy.hhs.ccdf.child_care_subsidy_programs
        ):
            in_tennessee = spm_unit.household("state_code", period) == StateCode.TN
            if in_tennessee.any() and all(
                simulation._get_recorded_input_array(variable, year) is None
                for variable in (
                    "childcare_expenses",
                    "child_care_subsidies",
                    "tn_child_care_subsidies",
                )
            ):
                # Spread the annual bill evenly and deduct the subsidy in the
                # month it pays. Other subsidy amounts keep their usual periods.
                gross = add(spm_unit, period, ["pre_subsidy_childcare_expenses"])
                other_subsidies = spm_unit("child_care_subsidies", period) - spm_unit(
                    "tn_child_care_subsidies", period
                )
                paid = max_(gross - other_subsidies - spm_unit("tn_ccap", period), 0)
                childcare = where(in_tennessee, paid, childcare)
        expenses = childcare + spm_unit("care_expenses", period)
        share = spm_unit("snap_expense_counted_share", period)
        return expenses * share
