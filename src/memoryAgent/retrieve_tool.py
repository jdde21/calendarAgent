from shared.utils import embed, get_client, js, retrieve, to_namespace
from workers import env


async def retrieve(question, filename=None):
    GOOGLE_API_KEY = getattr(env, "GOOGLE_API_KEY", None)
    client = get_client(GOOGLE_API_KEY)
    [vector] = await embed(client, [question])

    options = {"topK": 5, "returnMetadata": "all"}
    if filename:  # without a filename, search all files
        options["namespace"] = to_namespace(filename)

    res = await env.VECTORIZE.query(js(vector), js(options))
    if hasattr(res, "to_py"):
        res = res.to_py()

    print(type(res), res)  # temporary, to check the shape

    context = ""
    for match in res["matches"]:
        context += match["metadata"]["text"] + "\n\n---\n\n"

    return context
