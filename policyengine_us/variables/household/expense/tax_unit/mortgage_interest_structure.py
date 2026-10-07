from policyengine_us.model_api import *


def _mortgage_balance_cap(
    origination_year, pre_tcja_cap, post_tcja_cap, pre_tcja_origination_year
):
    # An origination year of 0 means no mortgage; treat as post-TCJA so the
    # lower cap applies (harmless because the balance will also be 0).
    return where(
        (origination_year > 0) & (origination_year <= pre_tcja_origination_year),
        pre_tcja_cap,
        post_tcja_cap,
    )


def _limited_mortgage_balance(first_balance, second_balance, first_cap, second_cap):
    # Under §163(h)(3)(F), pre-TCJA debt keeps the $1M cap and post-TCJA debt
    # gets max(0, $750K − pre_TCJA_debt).  This is equivalent to computing the
    # combined deductible balance as:
    #   min(larger_cap, max(larger_balance, smaller_cap))
    # where "larger/smaller" refer to the balance sizes (not vintages).
    first_is_smaller = first_balance < second_balance
    smaller_cap = where(first_is_smaller, first_cap, second_cap)
    larger_cap = where(first_is_smaller, second_cap, first_cap)
    larger_balance = max_(first_balance, second_balance)
    return min_(larger_cap, max_(larger_balance, smaller_cap))


def _qualified_loan_limit(
    first_balance, second_balance, first_cap, second_cap, home_equity_cap
):
    # Publication 936 Table 1 (2017), lines 1-8: the acquisition-debt
    # limit plus up to home_equity_cap of the debt above it. PE-US has no
    # home-value input, so assume each home is worth at least its mortgage;
    # the fair-market-value limit on home-equity debt therefore does not bind.
    total_balance = first_balance + second_balance
    acquisition_limit = min_(
        total_balance,
        _limited_mortgage_balance(first_balance, second_balance, first_cap, second_cap),
    )
    home_equity = min_(home_equity_cap, total_balance - acquisition_limit)
    return acquisition_limit + home_equity


def _deductible_share(total_balance, qualified_loan_limit):
    # When no acquisition-debt balance is provided, assume the mortgage is
    # within the statutory caps and fully deductible, rather than treating a
    # $0 balance as making the interest entirely non-deductible.
    deductible_share = np.ones_like(
        total_balance, dtype=np.result_type(total_balance, np.float32)
    )
    return min_(
        1,
        np.divide(
            qualified_loan_limit,
            total_balance,
            out=deductible_share,
            where=total_balance > 0,
        ),
    )


class first_home_mortgage_balance(Variable):
    value_type = float
    entity = TaxUnit
    label = "First home mortgage balance"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Outstanding balance on the first home acquisition mortgage used to "
        "calculate the federal mortgage interest deduction."
    )


class second_home_mortgage_balance(Variable):
    value_type = float
    entity = TaxUnit
    label = "Second home mortgage balance"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Outstanding balance on the second home acquisition mortgage used to "
        "calculate the federal mortgage interest deduction."
    )


class first_home_mortgage_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "First home mortgage interest"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "DEPRECATED (issue #9275): use the person-level home_mortgage_interest "
        "input instead; the deduction only ever uses the first+second sum, and "
        "this input is read only when no person-level interest is reported. "
        "Kept temporarily so existing datasets that supply it keep working; "
        "removal is scheduled once certified microdata stops exporting it."
    )


class second_home_mortgage_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "Second home mortgage interest"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "DEPRECATED (issue #9275): use the person-level home_mortgage_interest "
        "input instead; the deduction only ever uses the first+second sum, and "
        "this input is read only when no person-level interest is reported. "
        "Kept temporarily so existing datasets that supply it keep working; "
        "removal is scheduled once certified microdata stops exporting it."
    )


class first_home_mortgage_origination_year(Variable):
    value_type = int
    entity = TaxUnit
    label = "First home mortgage origination year"
    definition_period = YEAR
    default_value = 0
    documentation = "Calendar year when the first home acquisition mortgage originated."


class second_home_mortgage_origination_year(Variable):
    value_type = int
    entity = TaxUnit
    label = "Second home mortgage origination year"
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Calendar year when the second home acquisition mortgage originated."
    )


class home_mortgage_interest_tax_unit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Tax unit home mortgage interest"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Total home mortgage interest. The person-level home_mortgage_interest "
        "input is canonical; the deprecated structured first/second interest "
        "inputs are used only when no person-level interest is reported "
        "(existing datasets still supply them — see issue #9275)."
    )

    def formula(tax_unit, period, parameters):
        reported_interest = add(tax_unit, period, ["home_mortgage_interest"])
        structured_interest = add(
            tax_unit,
            period,
            ["first_home_mortgage_interest", "second_home_mortgage_interest"],
        )
        return where(reported_interest > 0, reported_interest, structured_interest)


class deductible_mortgage_interest_tax_unit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Tax unit deductible mortgage interest"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Federal deductible mortgage interest after applying the statutory "
        "acquisition-debt caps to up to two mortgages and, before 2018, the "
        "home-equity debt allowance."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/163"

    def formula(tax_unit, period, parameters):
        first_balance = tax_unit("first_home_mortgage_balance", period)
        second_balance = tax_unit("second_home_mortgage_balance", period)
        first_year = tax_unit("first_home_mortgage_origination_year", period)
        second_year = tax_unit("second_home_mortgage_origination_year", period)
        total_balance = first_balance + second_balance
        # Falls back to reported person-level interest when the structured
        # first/second inputs are absent.
        total_interest = tax_unit("home_mortgage_interest_tax_unit", period)

        filing_status = tax_unit("filing_status", period)
        p = parameters(period).gov.irs.deductions.itemized.interest.mortgage
        pre_tcja_cap = p.pre_tcja_cap[filing_status]
        post_tcja_cap = p.cap[filing_status]
        pre_tcja_origination_year = p.pre_tcja_origination_year

        first_cap = _mortgage_balance_cap(
            first_year,
            pre_tcja_cap,
            post_tcja_cap,
            pre_tcja_origination_year,
        )
        second_cap = _mortgage_balance_cap(
            second_year,
            pre_tcja_cap,
            post_tcja_cap,
            pre_tcja_origination_year,
        )
        qualified_loan_limit = _qualified_loan_limit(
            first_balance,
            second_balance,
            first_cap,
            second_cap,
            p.home_equity_cap[filing_status],
        )
        deductible_share = _deductible_share(total_balance, qualified_loan_limit)
        return total_interest * deductible_share


class pre_tcja_mortgage_interest_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "Mortgage interest deductible only under pre-TCJA limits"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Home mortgage interest deductible under 26 U.S.C. 163(h)(3) as in "
        "effect for 2017 ($1,000,000 acquisition debt plus $100,000 home-equity "
        "debt, half for married filing separately) but not under the federal "
        "limits for the year. California, Hawaii, New York and Arkansas add "
        "this adjustment to the federal amount. It is zero when no balance "
        "is provided, and zero before 2018."
    )
    reference = [
        "https://www.ftb.ca.gov/forms/2025/2025-540-ca-instructions.html",
        "https://www.tax.ny.gov/pdf/current_forms/it/it196i.pdf#page=3",
        "https://files.hawaii.gov/tax/forms/2025/n11ins.pdf",
        "https://www.irs.gov/pub/irs-prior/p936--2017.pdf",
    ]

    def formula(tax_unit, period, parameters):
        # The federal deductible and non-deductible amounts sum to exactly
        # the interest pool subject to federal limits. Deriving the pool from
        # them keeps this adjustment consistent if the pool gains components;
        # a concurrent PR adds mortgage points to it.
        pool = add(
            tax_unit,
            period,
            [
                "deductible_mortgage_interest_tax_unit",
                "non_deductible_mortgage_interest_tax_unit",
            ],
        )
        first_balance = tax_unit("first_home_mortgage_balance", period)
        second_balance = tax_unit("second_home_mortgage_balance", period)
        total_balance = first_balance + second_balance
        filing_status = tax_unit("filing_status", period)
        p = parameters(period).gov.irs.deductions.itemized.interest.mortgage
        pre_cap = p.pre_tcja_cap[filing_status]
        pre_he_cap = p.pre_tcja_home_equity_cap[filing_status]
        pre_share = _deductible_share(
            total_balance,
            _qualified_loan_limit(
                first_balance, second_balance, pre_cap, pre_cap, pre_he_cap
            ),
        )
        return max_(
            0,
            pool * pre_share
            - tax_unit("deductible_mortgage_interest_tax_unit", period),
        )


class non_deductible_mortgage_interest_tax_unit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Tax unit non-deductible mortgage interest"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Home mortgage interest that is not deductible federally because it "
        "exceeds the acquisition-debt caps."
    )

    def formula(tax_unit, period, parameters):
        total_interest = tax_unit("home_mortgage_interest_tax_unit", period)
        deductible_interest = tax_unit("deductible_mortgage_interest_tax_unit", period)
        return max_(0, total_interest - deductible_interest)
