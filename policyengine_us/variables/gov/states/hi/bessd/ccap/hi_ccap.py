from policyengine_us.model_api import *


class hi_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Hawaii CCAP benefit amount"
    definition_period = MONTH
    defined_for = "hi_ccap_eligible"
    reference = (
        # PDF pages 9, 36-37, 71
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
        # PDF pages 28-29
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=28",
    )

    def formula(spm_unit, period, parameters):
        # Before August 6, 2021, use the payment calculation under HAR 17-798.2-14(b).
        maximum_monthly_rate = add(spm_unit, period, ["hi_ccap_maximum_monthly_rate"])
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_rate)
        copay = spm_unit("hi_ccap_copay", period)
        return max_(capped_expenses - copay, 0)

    def formula_2021_08_06(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        in_care = person("is_child", year) & (
            person("childcare_hours_per_week", year) > 0
        )
        # Allocate the unit bill across children in care before applying eligibility.
        person_bill = person("pre_subsidy_childcare_expenses", year)
        bill_weight = where(in_care, max_(person_bill, 0), 0)
        # Split evenly among children in care when none has a positive bill.
        has_positive_weights = spm_unit.project(spm_unit.sum(bill_weight) > 0)
        bill_weight = where(has_positive_weights, bill_weight, in_care)
        total_weight = spm_unit.project(spm_unit.sum(bill_weight))
        child_share = bill_weight / where(total_weight > 0, total_weight, 1)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        child_charge = child_share * spm_unit.project(max_(unit_bill, 0))

        # HAR 17-798.3-16(a)(4): compare the charge and rate for each eligible child.
        rate = person("hi_ccap_maximum_monthly_rate", period)
        capped_expenses = spm_unit.sum(min_(child_charge, max_(rate, 0)))

        p = parameters(period).gov.states.hi.bessd.ccap.copay
        provider = person("hi_ccap_provider_category", period)
        qualifying_provider = np.isin(provider.decode_to_str(), p.waiver_providers)
        # HAR 17-798.3-16(b): each qualifying child can reduce the family copay.
        waiver = spm_unit.sum(
            where(
                (rate > 0) & qualifying_provider,
                min_(child_charge, p.waiver_amount),
                0,
            )
        )
        net_copay = max_(spm_unit("hi_ccap_copay", period) - waiver, 0)
        return max_(capped_expenses - net_copay, 0)
