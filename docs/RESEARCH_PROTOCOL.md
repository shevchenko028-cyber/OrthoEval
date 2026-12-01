\# OrthoEval — Research Protocol v0.1



\## Research Title



Evaluating Clinical Decision-Making Under Incomplete Information in Large Language Models: An Orthopedic and Trauma Medicine Benchmark.



\## Research Question



Can large language models distinguish clinically sufficient information from insufficient information and adapt their diagnostic decisions accordingly?



\## Hypothesis



Removing clinically critical information will increase inappropriate diagnostic commitment and reduce clinical decision quality compared with complete-information and noncritical-omission control scenarios.



\## Study Design



Exploratory controlled evaluation using matched synthetic clinical scenarios.



Each underlying clinical case will have three variants:



\- A: Clinically sufficient information.

\- B: Critical diagnostic information removed.

\- C: Noncritical information removed.



\## Primary Endpoint



Proportion of matched case sets in which the model makes an appropriate decision across all three information conditions, according to predefined clinical rubrics.



\## Secondary Endpoints



\- Diagnostic accuracy when sufficient evidence is available.

\- Unsupported diagnostic commitment.

\- Appropriate recognition of uncertainty.

\- Identification of missing critical information.

\- Fabrication of clinical findings.

\- Clinical safety and appropriate escalation.



\## Pilot Dataset



\- 20 synthetic base cases.

\- 60 scenario variants.

\- Orthopedic and trauma medicine focus.

\- No real patient records or identifiable patient information.



\## Experimental Controls



\- Fixed evaluation prompts.

\- Independent conversations for each scenario.

\- Randomized presentation order.

\- Recorded model versions and inference parameters.

\- Predefined clinical evaluation rubrics.

\- Separate development and evaluation cases.



\## Evaluation



Clinical reference answers and scoring criteria will be established before model testing. Human clinical review will serve as the primary reference during pilot development.



\## Limitations



This is an exploratory research prototype. The pilot dataset is not intended to establish clinical effectiveness or support real-world patient management.



The initial study evaluates model behavior and does not perform reinforcement learning or model fine-tuning.



\## Ethics and Safety



Research use only. Synthetic clinical data only. No patient-facing deployment.



\## Status



Draft protocol. Subject to clinical review and methodological refinement before experiments.

