# Week 0 notes

## Orientation reading
- "Building effective agents" (Anthropic)
- Platform "Features overview"

## 5 takeaways
1.General takeaway - The most successful implementations are not using complex frameworks or specialized libraries.They are built with simple, composable patterns.
2. Agents - have to be autonomous in terms of what tools it chooses for performing the task at hand, while a workflow is a set of predefined task and tools, generally embeded in the code. Agents are fully autonomous systems that operate independently over extended periods, using various tools to accomplish complex tasks.
3. Workflows are systems where LLMs and tools are orchestrated through predefined code paths.
4. Agents, on the other hand, are systems where LLMs dynamically direct their own processes and tool usage, maintaining control over how they accomplish tasks
4. Agentic systems often trade latency and cost for better task performance, and you should consider when this tradeoff makes sense.
5. Workflows are good for well defined tasks - where predictibility is needed (even for complex tasks involving a set workflows)
6. Agents provide more flexibility and model-driven decision-making
7. The augmented LLM—and progressively increase complexity, from simple compositional workflows to autonomous agents - LLM enhanced with augmentations such as retrieval, tools, and memory.
8. The basic building block of agentic systems is an LLM enhanced with augmentations such as retrieval, tools, and memory
9. Basic of a multillm workflow involves - Prompt chaining, Parallelization: sectioning and voting, and Routing.
10. Orchestrator-workers is also a workflow framework - In the orchestrator-workers workflow, a central LLM dynamically breaks down tasks, delegates them to worker LLMs, and synthesizes their results.
11. Workflow: Evaluator-optimizer
In the evaluator-optimizer workflow, one LLM call generates a response while another provides evaluation and feedback in a loop.



