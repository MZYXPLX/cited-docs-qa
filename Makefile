# Shortcuts run from the repository root. On Windows without make, run the command itself
# from backend/ or frontend/.

.PHONY: eval gen-api

# Score the assistant on the fixed question set. Needs the database and the sample corpus.
# A real run needs VOYAGE_API_KEY and ANTHROPIC_API_KEY in backend/.env.
#   make eval
#   make eval ARGS="--subset smoke --fake"
eval:
	cd backend && uv run cited eval $(ARGS)

# Write the front end's types again from the API's schema, after changing what the API sends.
# Needs uv and `npm ci` in frontend/; no database and no keys.
gen-api:
	cd frontend && npm run gen:api
