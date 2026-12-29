# LinkedIn post (edit freely)

**A failed pump costs millions of naira. So does a pump running faster than it needs to. I put numbers on both.**

I built the Pump Decision Lab in Python (pandas, NumPy, SciPy, Matplotlib) using a five-pump dataset, and asked two practical questions.

**1. When is maintenance worth paying for?**
With a Weibull wear-out model and a naira cost model, I found the service interval that minimises total cost, and the failure risk (about 8%) above which servicing beats waiting. Servicing at the optimum cost roughly 62% less than running to failure, under my placeholder costs.

**2. Can speed save energy?**
The pumps run anywhere from 1,000 to 3,000 RPM. Because pump power falls with the cube of speed, capping the top speed at 80% saves about 9% of the electricity for only 3% less flow.

The part I liked most: whether the speed cap pays back in months or years depends on one question, are the variable-speed drives already fitted? Engineering and finance meeting in one number.

Everything is in one config file, so anyone can drop in their own plant's costs. Code, tests and a plain-language walkthrough are on GitHub.

I'm a mechanical engineer who enjoys the point where machinery, data and money meet, building systems that are smarter and more sustainable.

GitHub: [link]

#MechanicalEngineering #Industry40 #PredictiveMaintenance #EngineeringEconomics #Sustainability #Python
