1. https://platform.claude.com/docs/en/get-started - calling using python - create account>authenticate>API key>store as env variable not redable by git> install anthropic > paste code after importing anthropic. Client Message create include - model, max tokens, and message with (role and content)  
2. What we receive from claude is a block. So, we extract out what we want from that block -- for block in message.content: if block.type == "text":print(block.text) - for extracting text only from the message
3. * temperature, top_p, and top_k sampling parameters are not supported on Claude 4.7 and beyond
4. Using message API has multiple request patterns - basic request, multi-turn conversations, mid-conversation system messages, prefill and its alternatives, and images
    Basic Request - basic request is a simple one request system where we define the user message under message.create (along with the default things like model, max_tokens, and message - this includes role and content). Some times the stop_reason can also be refusals
    
    Multi-Turn Requests: - Multi-turn requests are the requests where we provide full converastion history with each request to message API. 

    Mid conversation system role: To add a new system instruction partway through a conversation, include a message with "role": "system" right after a user turn. A mid-conversation system message lets you append a {"role": "system", ...} block inside the messages array partway through a chat so Claude treats a new rule as a system instruction—not user text—without editing the top-level system prompt and breaking your prompt cache. Mid conversation system prompt cannot be the first message in message. A mid-conversation system role message does not invalidate any cached prefix

    Prefiling claudes response:Prefill is an old techinique and is not supported by newer models. A prefill is text that you write in an assistant message and put last in messages. An assistant message anywhere else in messages isn’t a prefill. Claude continues the prefilled text, and the response holds only the continuation. Check multiple alternatives available for prefill. For structured outputs, use Pydantic model to create structured response. Also, us estrict tool usage for specific format in json.

    message create - when you create a message, it sends a structured list of input messages with text and/or image content, and the model will generate the next message in the conversation.The Messages API can be used for either single queries or stateless multi-turn conversations. Their are multiple controllable parameters in a message.
    Stop reason - Their are multiple stop reasons. stop reason = End turn, means that claude has completed its response naturally, max_tokens means it reached mac tokens, stop_sequence - it emitted one of our stop sequences

5. create message - when we create a message, we can send multiple parameters with it, which if not defined, default varisable for those parameters are considered by claude.
6. Count Tokens in messages -  Token Count API can be used to count the number of tokens in a Message, including tools, images, and documents, without creating it. (count_tokens)
7. Create Message batch - 
8. Streaming messages - Stream Messages API responses incrementally with server-sent events, including text, tool use, and thinking deltas.
When creating a Message, you can set "stream": true to incrementally stream the response using server-sent events (SSE).
9. Chossing a model - different models for different usage/use cases
10. Claude proicing - varies by model strength. Measured in million tokens. Output tokens cost 4X of input tokens
11. Rate Limit - Spend limits set a maximum monthly cost an organization can incur for API usage. 
                 Rate limits set the maximum number of API requests an organization can make over a defined period of time.
12. The Token Count API can be used to count the number of tokens in a Message, including tools, images, and documents, without creating it.The token counting endpoint accepts the same structured list of inputs for creating a message, including support for system prompts, tools, images, and PDFs. The response contains the total number of input tokens.