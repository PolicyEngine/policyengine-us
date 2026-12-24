from policyengine_us.model_api import *


class tip_income_after_sstb_net_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Tip income after the SSTB business net income limit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=100",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=104",
    )
    documentation = (
        "Tips for the IRS SSTB transition after limiting tips from each "
        "self-employed SSTB to its positive net income, including tips. "
        "The default uses reported SSTB self-employment income as the net "
        "profit of one tip-producing business when there are no wages "
        "or other self-employment income, then subtracts deductions "
        "allocable to that business. With no self-employment income "
        "entered, the income inputs cannot tell an SSTB that breaks even "
        "exactly from an SSTB employee whose wages were not entered. The "
        "model limits tips to $0 only when is_self_employed and "
        "business_is_sstb are both true and there are no wages, farm, "
        "partnership or S corporation income. Otherwise it keeps all "
        "reported tips, so for a break-even business set both flags or "
        "supply this variable. For tips from mixed jobs or businesses, "
        "supply employee and non-SSTB tips plus the separately limited "
        "tips from each SSTB."
    )

    def formula(person, period, parameters):
        tips = person("tip_income", period)
        self_employment_income = person("self_employment_income", period)
        sstb_income = person("sstb_self_employment_income", period)
        legacy_sstb_income = where(
            person("business_is_sstb", period), self_employment_income, 0
        )
        # Zero profit alone does not identify a break-even business: an SSTB
        # employee whose wages were not entered has the same incomes. Partners
        # and S corporation shareholders can also set is_self_employed, so
        # any income they report from those entities rules this case out.
        breaks_even = (
            person("is_self_employed", period)
            & person("business_is_sstb", period)
            & (self_employment_income == 0)
            & (sstb_income == 0)
            & (person("partnership_income", period) == 0)
            & (person("s_corp_income", period) == 0)
        )
        has_only_sstb_income = ((sstb_income != 0) & (self_employment_income == 0)) | (
            (sstb_income == 0) & (legacy_sstb_income != 0)
        )
        sole_sstb = (
            (has_only_sstb_income | breaks_even)
            & (person("employment_income", period) == 0)
            & (person("farm_operations_income", period) == 0)
            & (person("partnership_self_employment_net_earnings", period) == 0)
        )
        deductions = add(
            person,
            period,
            [
                "self_employment_tax_ald_person",
                "self_employed_health_insurance_ald_person",
                "self_employed_pension_contribution_ald_person",
            ],
        )
        net_income = sstb_income + legacy_sstb_income - deductions
        return where(sole_sstb, min_(tips, max_(net_income, 0)), tips)
