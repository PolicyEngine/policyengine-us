from policyengine_us.model_api import *


class qualified_medicaid_waiver_payments(Variable):
    value_type = float
    entity = Person
    label = "Qualified Medicaid waiver payments"
    unit = USD
    documentation = (
        "The part of employment_income that is Medicaid waiver pay, including "
        "California In-Home Supportive Services (IHSS) pay, for caring for a "
        "person who lives with the provider in the provider's home. Enter the "
        "pay in employment_income as well, so payroll tax, market income and "
        "benefit programs count it; this input only marks it as excludable. "
        "IRS Notice 2014-7 treats it as difficulty of care payments "
        "excludable under IRC 131, so it is subtracted from federal gross "
        "income and stays out of federal and California AGI. Pennsylvania "
        "still taxes it as compensation. Pay to a "
        "provider who lives elsewhere is taxable wages and is not entered "
        "here. The excluded pay counts as earned income only for people who "
        "elect it: elects_medicaid_waiver_payments_in_earned_income (EITC, "
        "and the child and dependent care credit), "
        "elects_medicaid_waiver_payments_in_actc_earned_income (additional "
        "child tax credit, and the child and dependent care credit) and "
        "ca_elects_medicaid_waiver_payments_in_earned_income (CalEITC, YCTC "
        "and FYTC). The California child and dependent care credit never "
        "counts the pay. All default to not elected, which can leave a provider "
        "with no other earnings without these credits; set them to true to "
        "model a filer who elects."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/131",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        "https://www.irs.gov/individuals/certain-medicaid-waiver-payments-may-be-excludable-from-income",
        "https://www.ftb.ca.gov/file/personal/income-types/in-home-support-services.html",
    )
