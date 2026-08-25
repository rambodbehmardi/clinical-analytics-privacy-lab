# Limitations

- The resources are FHIR-like examples, not validated FHIR resources.
- No OMOP mapping, terminology service, profile validation, or interoperability certification is included.
- The lab does not model consent, identity resolution, record linkage, clinical semantics, or care workflows.
- k-anonymity protects only the defined release table and quasi-identifier set. It does not prevent every linkage, differencing, or repeated-release attack.
- The fast path uses SQLite and does not demonstrate distributed throughput, high availability, or production operations.
- The optional container path is a reference decomposition; the SQLite path is the default tested implementation.
- Generated dates and codes have no clinical meaning.
- No performance number is published without a reproducible benchmark and machine description.
