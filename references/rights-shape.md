# rights.json shape

```json
{
  "realistic_ai_video": false,
  "synthetic_voice": true,
  "voice_is_own_clone": true,
  "synthetic_likeness": false,
  "ai_music": false,
  "music": "platform_library",
  "disclosed_on": ["youtube_shorts"],
  "real_people": [{"name": "Name seen or heard", "cleared": false}],
  "brand_logos": [{"name": "Brand shown", "cleared": false}]
}
```

- `music`: one of `original`, `platform_library`, `licensed`, `none`, `commercial_unlicensed`, `unknown`. The last two are a FIX.
- `real_people` and `brand_logos`: an entry is a name string (treated as not cleared) or an object with `cleared`.
- `disclosed_on`: platforms where the user has already switched on the AI label.
- Every field is optional. Missing means false or empty.
