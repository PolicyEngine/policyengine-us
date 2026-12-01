The following adjustments have been made in this reform:
Alabama: Neutralize dependent exemptions
California: Remove the dependent exemption structure from `ca_exemptions`
Georgia: Remove the dependent exemption structure from `ga_exemptions`
Hawaii: Change the `exemptions_count` to `head_spouse_count_not_dependent_elsewhere`
Illinois: Neutralize dependent exemptions
Indiana: Change the `tax_unit_size` to `head_spouse_count`
Iowa: Remove the dependent exemption structure from `ia_exemption_credit`
Kansas: Before 2024, count one ordinary exemption per filer who cannot be claimed as a dependent. From 2024, keep the filing-status amount.
Louisiana: Neutralize dependent exemptions
Maryland: Keep the filers’ own exemptions, including $3,200 for a low-income single filer who can be claimed.
Massachusetts: Remove the dependent exemption structure from `ma_income_tax_exemption_threshold`
Michigan: Keep the filers’ own exemptions and the special disability and qualified disabled veteran allowances. Remove ordinary dependent exemptions that the claimant filing exception restores.
Minnesota: Neutralize dependent exemptions
Mississippi: Neutralize dependent exemptions
Montana: Neutralize the dependent exemptions person
Nebraska: Keep the personal exemption credit for each filer who is ineligible for a federal child or dependent credit on another return.
New Jersey: Neutralize dependent exemptions
New Mexico: Neutralize the deduction for certain dependents
New York: Neutralize dependent exemptions
North Carolina: Neutralize the child deduction
Ohio: Remove `is_tax_unit_dependent` from the exemption eligibility criteria
Oklahoma: Remove the dependents from the total exemptions
Rhode Island: Change the `exemptions_count` to `head_spouse_count_not_dependent_elsewhere`
South Carolina: Neutralize dependent exemptions
Utah: Neutralize the personal exemption amount
Vermont: Keep the taxpayer’s exemption when eligible. On a joint return, also keep the spouse’s exemption when eligible.
Virginia: Only apply the personal exemptions to a head or spouse who cannot be claimed as a dependent
West Virginia: Keep $2,000 per independent filer and $500 per filer who can be claimed as a dependent.
Wisconsin: Change the `exemptions_count` to `head_spouse_count_not_dependent_elsewhere`
Arizona: Neutralize dependent exemptions
Arkansas: Neutralize dependent exemptions
Delaware: Count eligible filers in `de_personal_credit_potential`. The applied credit remains limited by tax liability. Filing Status 4 uses `de_personal_credit_indv` and retains its dependent allocation.
Idaho: Neutralize dependent exemptions CTC
Iowa: Change the `tax_unit_size` to `head_spouse_count`
Kentucky: Change the `tax_unit_size` in family_size to `head_spouse_count`
Maine: Neutralize dependent exemptions
Oklahoma: Remove CTC portion and update return

The reform preserves the claimable-filer restriction on ordinary personal exemptions
or credits in California, Delaware, Hawaii, Kansas before 2024, Ohio, Oklahoma,
Rhode Island, Vermont, Virginia, and Wisconsin. A claimable filer keeps their
own allowance in Georgia, Indiana, Iowa, Kansas from 2024, Maryland, and
Massachusetts. Kentucky keeps the filer in its family-size calculation.
