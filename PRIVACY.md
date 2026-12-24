# Privacy

This plugin sends data to one service, Allius (`https://allius.app`), and only from the **Redact** tool.

## What is sent

- **Redact** sends the text you give it, the settings you chose (mode, hide organisations, strict, terms to keep) and, if you pass one, the map of an earlier Redact. The API key goes only in the `Authorization` header.
- **Checking the key** reads your usage (`GET /v1/usage`). No text is sent.
- **Restore** sends nothing. It runs inside Dify.

## What Allius keeps

As Allius states on [allius.app/developers](https://allius.app/developers) and in its [privacy policy](https://allius.app/privacy-policy): the text is checked and returned, and the map of stand-ins to real values is sent back and not stored. Nothing is used to train AI, sold, or used for ads. Requests are counted per key for billing. The reply from your model never reaches Allius, because Restore runs inside Dify.

## What the plugin keeps

Nothing. It has no storage, no logs of its own and no analytics. The map lives only in your workflow's variables, under Dify's own retention settings.

## Questions

Email support@secureai.one or open an issue at https://github.com/secureaione-jpg/dify-plugin-allius/issues.
