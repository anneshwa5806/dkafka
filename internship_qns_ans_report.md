# Internship Report: Structured Prompt Evaluation

---

## Q1. Was the structured prompt sequence significantly better than the simple prompt for the small model?

The structured prompt sequence was notably better than a simple prompt for the small model. The step-by-step flow — **User Experience → Architect → Coder → Verifier** — helped the model understand requirements more clearly, organize code more effectively, and reduce errors.

The benefit was most visible with **complex games**, where the additional phases made it easier for the model to handle multiple features and logic simultaneously. For **simpler games**, the difference was less pronounced, as a basic prompt was already sufficient to produce a working result — though the structured sequence still offered marginal improvements.

---

## Q2. Was the small model's structured output comparable to Claude Sonnet's output?

The structured output of the small model (Qwen) was **partially comparable** to Claude Sonnet's output. For simple games, the two were close in terms of functionality and code quality. However, Claude Sonnet consistently produced cleaner code, made better design decisions, and handled edge cases more reliably.

Structured prompting significantly improved Qwen's performance, but it did not fully close the gap with the larger model.

---

## Q3. How did the answer change as the game got more complex?

As game complexity increased, the **performance gap between models widened**. For simpler games like Tic-Tac-Toe, Qwen with structured prompting came close to Claude Sonnet's output. For more complex games like the Dino game — which required handling game logic, animations, collision detection, jumping physics, obstacle generation, and scoring — Claude Sonnet produced more reliable and complete results.

Structured prompting improved Qwen's success rate substantially, but the gap grew larger as the requirements became more interdependent.

---

## Conclusion

Structuring prompts through distinct phases (UX → Architect → Coder → Verifier) allowed the small AI model to produce better results, particularly for simpler games. This approach provided clearer requirements, better-structured code, and fewer common errors.

The Tic-Tac-Toe example demonstrated that Qwen's structured output was close to Claude Sonnet's, given the game's relatively straightforward logic. As complexity grew — as seen with the Dino game, which involved multiple interdependent systems — the differences between the two models became more pronounced. Claude Sonnet handled complex game behaviors more consistently and with greater reliability.

**Key takeaway:** Prompt structure can meaningfully improve a smaller AI model's performance, enabling it to produce quality output for simpler tasks. For highly complex tasks, however, the advantages of a larger model remain significant even with optimized prompting.
