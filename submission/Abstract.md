# JalRakshak AI: Leak Detection, Location and Isolation Planning for City Water Networks

**Team HackBots:** Devaansh Sharma, Nitin Singh
**Event:** TiH Physical AI Hackathon, IIT Bombay (Track: AI in Water Management)

## Abstract

Indian cities lose a large part of the water they treat and pump; one 2025 estimate puts average urban non-revenue water at about 38% [1]. Underground leaks are often noticed only when water surfaces or residents complain, and even then the control room has to work out where the leak is and which valves to close.

JalRakshak AI answers three questions from a small set of sensors: *Is there a leak? Where is it? What should be closed?* A hydraulic digital twin of the EPANET Net3 benchmark network (92 junctions), built with WNTR, generates 40,000 simulated days with random leaks, uncertain demand and sensor noise. Inputs are physics-informed: pressure drop against the healthy network and the water balance of each of ten district zones, with city-wide demand swings removed. A single multi-task neural network then predicts leak presence, the leaking zone and the most likely junctions. An alarm is raised only after two abnormal checks in a row. The system compares isolation plans by re-simulating them, reports the water saved and every junction that would lose supply, and leaves the decision to a human operator.

On 6,000 simulated days not used in training, with 20 pressure loggers and 27 flow meters, the model separates leak from no-leak readings with **97.1% accuracy** (precision 99.1%, recall 92.8%), names the correct zone first time in **96.8%** of leaking readings, and places the exact junction in its top five in **94.1%**. Under the stricter two-check alarm rule used in the product, precision is 99.7% and recall 78.9%, and 95.4% of leak events are caught. On the same inputs and test days, a threshold alarm, logistic regression and a random forest reach 86.4%, 92.9% and 95.2% leak / no-leak accuracy; the physics-informed inputs account for much of the zone accuracy. A comparison of five sensor layouts shows that district flow meters matter far more than extra pressure loggers: with the same 10 loggers, adding them raises zone accuracy from 66.0% to 96.9%.

The work includes a complete control-room application (accounts and roles, incident workflow, audit log, crew messages in English, Hindi and Marathi) and a device API demonstrated with a virtual sensor node.

**Limits.** All results come from simulation and have not been validated on a real pipeline. Tiny leaks are the hardest (56.7% flagged), and when demand is three times less predictable than in training, detection falls to 66.0%. The proposed next step is a shadow-mode pilot on one district metered area, with calibration, retraining on local data and verification by controlled hydrant draws.

**Keywords:** water distribution network, leak detection, leak localization, district metered area, digital twin, EPANET, multi-task learning, non-revenue water

## Reference

[1] D. Desai, "The cost of leakage: how water losses fuel unsustainable choices", Observer Research Foundation, 2025. https://www.orfonline.org/expert-speak/the-cost-of-leakage-how-water-losses-fuel-unsustainable-choices
