# Allius PII Redaction for Dify

Hide names, emails, phone, card and ID numbers before an AI model sees them, then put the real values back in the reply.

[Allius](https://allius.app) swaps each detail for a realistic stand-in (a name stays a name, an email stays an email), so the model's answer still reads naturally. The real values go back in inside Dify: the reply is never sent to Allius.

Source: https://github.com/secureaione-jpg/dify-plugin-allius

## Setup

1. Create an API key at [allius.app/console](https://allius.app/console). It starts with `sai_`. The free plan includes 50,000 requests a month.
2. In Dify, install **Allius PII Redaction** from the Marketplace, open **Tools → Allius PII Redaction → Authorize**, and paste the key.

The plugin connects to one host, `https://allius.app`, over HTTPS.

## Tools

### Redact

Sends **Text** to Allius and returns:

| Output           | What it holds                                                                   |
| ---------------- | ------------------------------------------------------------------------------- |
| `redacted_text`  | The text with stand-ins in place. Send this to your model.                      |
| `map_json`       | Stand-in → real value, as JSON text. Pass it to Restore. Allius stores nothing. |
| `map`            | The same map as an object.                                                      |
| `redacted_count` | How many details were replaced.                                                 |

Settings:

- **Mode**: General, Medical (also hides medical details), Legal or Finance (also hide organisations and fail when unsure)
- **Hide organisations**: hide company names too
- **Strict**: fail instead of going ahead when Allius cannot decide whether a word is a name
- **Keep as written**: comma-separated terms to leave alone, such as a shared mailbox
- **Earlier map**: the `map_json` from an earlier Redact in the same conversation, so each person keeps the same stand-in

### Restore

Puts the real values back into **Reply** using **Map** (the `map_json` of Redact) and returns `restored_text`. It runs inside Dify and makes no network call.

## Example workflow

1. **Start**, with an input `message`.
2. **Allius → Redact**, Text: `message`.
3. **LLM**, prompt: Redact's `redacted_text`.
4. **Allius → Restore**, Reply: the LLM's `text`, Map: Redact's `map_json`.
5. **End**, output Restore's `restored_text`.

The model only sees "Write to Sylvie Nakashima at ingrid.sinclair@outlook.com". Your workflow gets the reply back with "Sara Whitfield" and "sara@example.com".

If Allius can't be reached or refuses the request, Redact fails the node, so the original text never goes on to the model. Don't add a fail branch that sends the original text instead.

In an agent, give the model both tools. Their descriptions tell it to send only `redacted_text` on.

## Limits

- Restore replaces whole stand-ins, their lower- and upper-case forms, and a first or last name written alone. A stand-in the model rewrote in another way (abbreviated, translated, inside a URL) stays as it is.
- Tool-call arguments the model writes are not restored. Run Restore on any text you pass on.

## Links

- [Allius API docs](https://allius.app/developers/docs)
- [Allius for agents (MCP server, SDKs, examples)](https://github.com/secureaione-jpg/allius-agent-kit)
- [Privacy](PRIVACY.md) and the [Allius privacy policy](https://allius.app/privacy-policy)

## License

MIT
