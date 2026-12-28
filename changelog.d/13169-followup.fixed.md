Fix missing tax-unit roles for children whose pay ended or whose residence or support rules out dependency.
Only under 18 does a later zero end earlier pay, and not on a joint return with fewer than two adults who aren't dependents. Neither a joint return with a dependent adult nor living together identifies a spouse under 18. Enter the head, the spouse and each dependent.

Two examples need explicit entries. For a self-supporting child after wages end, enter `is_tax_unit_dependent: false` to avoid $6,169 too little tax in 2027. For an unrelated part-year resident with $12,000 of survivor benefits, enter a separate tax unit to avoid $2,448 too much instead of $500 too little in 2025.
