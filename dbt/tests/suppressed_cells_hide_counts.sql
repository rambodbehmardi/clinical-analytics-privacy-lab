select *
from {{ ref('public_procedure_counts') }}
where suppressed = 1
  and (
      released_patient_count is not null
      or released_procedure_count is not null
  )
