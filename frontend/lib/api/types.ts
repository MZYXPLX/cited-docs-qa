// Generated from the back end's OpenAPI schema by `npm run gen:api`. Do not edit.
// Change backend/app/schemas.py and generate again.

export interface paths {
    "/ask": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Ask
         * @description A cited answer, or "I don't know" with the closest passages, from the documents the
         *     person may read. In demo mode a question may be refused (429): too long, too many, or the
         *     day's budget spent.
         */
        post: operations["ask"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/passages/{chunk_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Source Passage
         * @description One passage with the text around it, for reading a quote in context. A passage the
         *     person may not read is not found, as if it did not exist.
         */
        get: operations["getSourcePassage"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/traces": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Traces
         * @description Questions asked, newest first: the person's own, or everyone's for the administrator.
         *     In demo mode, the visitor's own. Times are UTC.
         */
        get: operations["listTraces"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/traces/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Trace Summary
         * @description Totals and latency over a period, for every channel but eval, over the traces the
         *     person may look at.
         */
        get: operations["getTraceSummary"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/traces/{trace_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Trace
         * @description One trace. One that the list would not show is not found.
         */
        get: operations["getTrace"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/overview/ask": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Ask Overview
         * @description What the person can ask about: the documents they may read.
         */
        get: operations["getAskOverview"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/documents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Documents
         * @description Every document the person may read, newest first, including those still being read and
         *     those that failed.
         */
        get: operations["listDocuments"];
        put?: never;
        /**
         * Upload Document
         * @description Add one PDF, Markdown or HTML file. It is read at once and indexed after the reply; the
         *     document list says when it is ready. A file with the same name replaces an earlier one the
         *     person may read, which keeps its groups; otherwise it is a new document. Only the
         *     administrator may give it groups.
         */
        post: operations["uploadDocuments"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/documents/{document_id}/chunks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get First Chunks
         * @description The opening passages of one document, in reading order. A document the person may not
         *     read is not found.
         */
        get: operations["getFirstChunks"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Source */
        get: operations["getSource"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/source/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Sync Status */
        get: operations["getSyncStatus"];
        put?: never;
        /**
         * Sync Source
         * @description Start reading the help centre, unless that is already under way. `getSyncStatus` says
         *     how it goes.
         */
        post: operations["syncSource"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/eval/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Eval Runs */
        get: operations["listEvalRuns"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/eval/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Eval Run */
        get: operations["getEvalRun"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/eval/runs/{run_id}/questions/{question_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Eval Question */
        get: operations["getEvalQuestion"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Answer Settings */
        get: operations["getAnswerSettings"];
        /**
         * Save Answer Settings
         * @description Replies with the settings as stored, which apply from the next question on.
         */
        put: operations["saveAnswerSettings"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/about": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get About
         * @description Whether this is a public demo, in which nothing can be changed, and where the code is.
         */
        get: operations["getAbout"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/connections": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Connections */
        get: operations["getConnections"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/people": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List People
         * @description The demo people the page can ask as, and the groups they are in. This is a demo switcher,
         *     not sign-in (D12).
         */
        get: operations["listPeople"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/access": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Access
         * @description Groups, people and the groups of each document that has been read. The administrator
         *     sees every one, including any no one can read, so that it can be given a group; anyone
         *     else sees only the documents they may read.
         */
        get: operations["getAccess"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/access/documents/{document_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Set Groups
         * @description Choose which groups may read a document. It applies from the next question on.
         */
        put: operations["setDocumentGroups"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/access/people/{person_id}/documents": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Searchable Documents
         * @description Ids of the documents a search by this person can return, worked out with the same test
         *     the search uses. Anyone may ask about themselves; only the administrator about others.
         */
        get: operations["getSearchableDocuments"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /**
         * About
         * @description What kind of copy of the app this is.
         */
        About: {
            /** Demomode */
            demoMode: boolean;
            /**
             * Writesenabled
             * @description False when documents, access and settings cannot be changed.
             */
            writesEnabled: boolean;
            /** Repositoryurl */
            repositoryUrl: string | null;
        };
        /** AccessDocument */
        AccessDocument: {
            /**
             * Documentid
             * Format: uuid
             */
            documentId: string;
            /** Title */
            title: string;
            kind: components["schemas"]["DocumentKind"];
            /**
             * Source
             * @description File name for an uploaded file, address for a help-centre or web page.
             */
            source: string;
            /** Groupids */
            groupIds: string[];
        };
        /** AccessGroup */
        AccessGroup: {
            /** Groupid */
            groupId: string;
            /** Name */
            name: string;
        };
        /** AccessOverview */
        AccessOverview: {
            /** Groups */
            groups: components["schemas"]["AccessGroup"][];
            /** People */
            people: components["schemas"]["Person"][];
            /** Documents */
            documents: components["schemas"]["AccessDocument"][];
        };
        /** Answer */
        Answer: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            status: "answered";
            question: components["schemas"]["Question"];
            /** Sentences */
            sentences: components["schemas"]["Sentence"][];
            /** Citations */
            citations: components["schemas"]["Citation"][];
            trace: components["schemas"]["TraceSummary"];
        };
        /** AnswerModel */
        AnswerModel: {
            /** Modelid */
            modelId: string;
            /** Name */
            name: string;
            /** Note */
            note: string;
        };
        /** AnswerSettings */
        AnswerSettings: {
            /** Model */
            model: string;
            /** Confidencethreshold */
            confidenceThreshold: number;
            /** Topk */
            topK: number;
        };
        /** AnswerSettingsOverview */
        AnswerSettingsOverview: {
            settings: components["schemas"]["AnswerSettings"];
            /** Models */
            models: components["schemas"]["AnswerModel"][];
        };
        /** ApiError */
        ApiError: {
            /** Detail */
            detail: string;
        };
        /** AskOverview */
        AskOverview: {
            /** Organisation */
            organisation: string;
            /**
             * Documents
             * @description Those that can be quoted from.
             */
            documents: components["schemas"]["DocumentSummary"][];
            /** Examplequestions */
            exampleQuestions: components["schemas"]["ExampleQuestion"][];
        };
        /** AskRequest */
        AskRequest: {
            /** Question */
            question: string;
            /**
             * Model
             * @description One of the offered answer models. Leave out for the one in the settings.
             */
            model?: string | null;
        };
        AskResult: components["schemas"]["Answer"] | components["schemas"]["Refusal"];
        /** Body_uploadDocuments */
        Body_uploadDocuments: {
            /**
             * File
             * Format: binary
             */
            file: string;
            /**
             * Groups
             * @description Who may read it. Without it, a new document joins Everyone.
             */
            groups?: string[] | null;
        };
        /** @enum {string} */
        Channel: "web" | "slack" | "cli" | "eval";
        /** Citation */
        Citation: {
            /**
             * Chunkid
             * Format: uuid
             */
            chunkId: string;
            /**
             * Documentid
             * Format: uuid
             */
            documentId: string;
            /** Documenttitle */
            documentTitle: string;
            /**
             * Page
             * @description PDF page number, or null for sources without pages.
             */
            page: number | null;
            /**
             * Heading
             * @description Section heading, or null when the source has none.
             */
            heading: string | null;
            /** Quote */
            quote: string;
            /**
             * Startoffset
             * @description Where `quote` starts in the chunk text, in UTF-16 code units, as JavaScript string indices count.
             */
            startOffset: number;
            /**
             * Endoffset
             * @description Where `quote` ends, counted the same way.
             */
            endOffset: number;
            /**
             * Marker
             * @description The number shown in the answer.
             */
            marker: number;
        };
        /** Connections */
        Connections: {
            slack: components["schemas"]["SlackConnection"];
            /** Keys */
            keys: components["schemas"]["ServiceKey"][];
        };
        /** DemoPeople */
        DemoPeople: {
            /** People */
            people: components["schemas"]["Person"][];
            /** Groups */
            groups: components["schemas"]["AccessGroup"][];
            /**
             * Defaultpersonid
             * @description Whom the API asks as when the page names no one.
             */
            defaultPersonId: string;
        };
        /** DocumentChunk */
        DocumentChunk: {
            /**
             * Chunkid
             * Format: uuid
             */
            chunkId: string;
            /** Page */
            page: number | null;
            /** Heading */
            heading: string | null;
            /** Text */
            text: string;
        };
        /** DocumentGroups */
        DocumentGroups: {
            /**
             * Groupids
             * @description With none, no one can read the document.
             */
            groupIds: string[];
        };
        /** @enum {string} */
        DocumentKind: "pdf" | "help-page" | "markdown" | "html";
        DocumentStatus: components["schemas"]["ReadyStatus"] | components["schemas"]["ProcessingStatus"] | components["schemas"]["FailedStatus"];
        /** DocumentSummary */
        DocumentSummary: {
            /**
             * Documentid
             * Format: uuid
             */
            documentId: string;
            /** Title */
            title: string;
            kind: components["schemas"]["DocumentKind"];
            /**
             * Source
             * @description File name for an uploaded file, address for a help-centre or web page.
             */
            source: string;
        };
        /** EvalQuestionDetail */
        EvalQuestionDetail: {
            /** Questionid */
            questionId: string;
            /** Question */
            question: string;
            type: components["schemas"]["QuestionType"];
            /** Expecteddocument */
            expectedDocument: string | null;
            /** Rank */
            rank: number | null;
            /** Refused */
            refused: boolean;
            verdict: components["schemas"]["Verdict"] | null;
            /** Quotesverified */
            quotesVerified: boolean | null;
            trace: components["schemas"]["TraceSummary"];
            /** Expectedanswer */
            expectedAnswer: string;
            /** Actualanswer */
            actualAnswer: string | null;
            /** Quotes */
            quotes: components["schemas"]["EvalQuote"][];
            /** Retrieved */
            retrieved: components["schemas"]["EvalRetrievedChunk"][];
            /** Judgereason */
            judgeReason: string;
        };
        /** EvalQuote */
        EvalQuote: {
            /** Chunkid */
            chunkId: string | null;
            /** Documenttitle */
            documentTitle: string | null;
            /** Quote */
            quote: string;
            /** Verified */
            verified: boolean;
        };
        /** EvalResult */
        EvalResult: {
            /** Questionid */
            questionId: string;
            /** Question */
            question: string;
            type: components["schemas"]["QuestionType"];
            /** Expecteddocument */
            expectedDocument: string | null;
            /** Rank */
            rank: number | null;
            /** Refused */
            refused: boolean;
            verdict: components["schemas"]["Verdict"] | null;
            /** Quotesverified */
            quotesVerified: boolean | null;
            trace: components["schemas"]["TraceSummary"];
        };
        /** EvalRetrievedChunk */
        EvalRetrievedChunk: {
            /**
             * Rank
             * @description 1 is the closest match.
             */
            rank: number;
            /**
             * Chunkid
             * Format: uuid
             */
            chunkId: string;
            /** Documenttitle */
            documentTitle: string;
            /** Page */
            page: number | null;
            /** Heading */
            heading: string | null;
            /**
             * Cited
             * @description The answer quotes this chunk.
             */
            cited: boolean;
            /** Text */
            text: string;
            /** Expected */
            expected: boolean;
        };
        /** EvalRun */
        EvalRun: {
            /** Runid */
            runId: string;
            /**
             * Startedat
             * Format: date-time
             */
            startedAt: string;
            /** Commit */
            commit: string;
            /** Model */
            model: string;
            /** Change */
            change: string;
            /** Questioncount */
            questionCount: number;
            /** Costusd */
            costUsd: number;
            scores: components["schemas"]["EvalScores"];
            /**
             * Mode
             * @description `fake` runs used stand-in models: their scores say nothing about quality.
             * @enum {string}
             */
            mode: "real" | "fake";
            /**
             * Subset
             * @enum {string}
             */
            subset: "full" | "smoke";
        };
        /** EvalRunDetail */
        EvalRunDetail: {
            /** Runid */
            runId: string;
            /**
             * Startedat
             * Format: date-time
             */
            startedAt: string;
            /** Commit */
            commit: string;
            /** Model */
            model: string;
            /** Change */
            change: string;
            /** Questioncount */
            questionCount: number;
            /** Costusd */
            costUsd: number;
            scores: components["schemas"]["EvalScores"];
            /**
             * Mode
             * @description `fake` runs used stand-in models: their scores say nothing about quality.
             * @enum {string}
             */
            mode: "real" | "fake";
            /**
             * Subset
             * @enum {string}
             */
            subset: "full" | "smoke";
            /** Results */
            results: components["schemas"]["EvalResult"][];
        };
        /** EvalScores */
        EvalScores: {
            recallAt5: components["schemas"]["Share"];
            /** Mrr */
            mrr: number;
            answerAccuracy: components["schemas"]["Share"];
            citationMatch: components["schemas"]["Share"];
            refusalPrecision: components["schemas"]["Share"];
            refusalRecall: components["schemas"]["Share"];
        };
        /** ExampleQuestion */
        ExampleQuestion: {
            /** Id */
            id: string;
            /** Text */
            text: string;
        };
        /** Extent */
        Extent: {
            /**
             * Unit
             * @enum {string}
             */
            unit: "page" | "section";
            /** Count */
            count: number;
        };
        /** FailedStatus */
        FailedStatus: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            state: "failed";
            /** Reason */
            reason: string;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** Health */
        Health: {
            /**
             * Status
             * @enum {string}
             */
            status: "ok" | "error";
            /**
             * Db
             * @enum {string}
             */
            db: "ok" | "error";
        };
        /** HelpCentreSource */
        HelpCentreSource: {
            /**
             * Sitemapurl
             * @description Null when no help centre is set up.
             */
            sitemapUrl: string | null;
            /** Pagesfound */
            pagesFound: number;
            /** Lastsyncedat */
            lastSyncedAt: string | null;
            /**
             * Synceveryminutes
             * @description Null when it is synced only by hand.
             */
            syncEveryMinutes: number | null;
        };
        /** LatencyBucket */
        LatencyBucket: {
            /**
             * Start
             * Format: date-time
             */
            start: string;
            /** Questions */
            questions: number;
            /**
             * P50Ms
             * @description Null when nothing was replied to.
             */
            p50Ms: number | null;
            /** P95Ms */
            p95Ms: number | null;
        };
        /** LibraryDocument */
        LibraryDocument: {
            /**
             * Documentid
             * Format: uuid
             */
            documentId: string;
            /** Title */
            title: string;
            kind: components["schemas"]["DocumentKind"];
            /**
             * Source
             * @description File name for an uploaded file, address for a help-centre or web page.
             */
            source: string;
            /** @description Null until the document has been read. */
            extent: components["schemas"]["Extent"] | null;
            /** Chunkcount */
            chunkCount: number | null;
            /** Sizebytes */
            sizeBytes: number;
            /**
             * Addedat
             * Format: date-time
             */
            addedAt: string;
            /**
             * Lastsyncedat
             * @description When it was last read, changed or not.
             */
            lastSyncedAt: string | null;
            /**
             * Updatedat
             * @description When its text last changed. Null until it has been read.
             */
            updatedAt: string | null;
            status: components["schemas"]["DocumentStatus"];
        };
        /**
         * Passage
         * @description An exact piece of text from one chunk of one document.
         */
        Passage: {
            /**
             * Chunkid
             * Format: uuid
             */
            chunkId: string;
            /**
             * Documentid
             * Format: uuid
             */
            documentId: string;
            /** Documenttitle */
            documentTitle: string;
            /**
             * Page
             * @description PDF page number, or null for sources without pages.
             */
            page: number | null;
            /**
             * Heading
             * @description Section heading, or null when the source has none.
             */
            heading: string | null;
            /** Quote */
            quote: string;
            /**
             * Startoffset
             * @description Where `quote` starts in the chunk text, in UTF-16 code units, as JavaScript string indices count.
             */
            startOffset: number;
            /**
             * Endoffset
             * @description Where `quote` ends, counted the same way.
             */
            endOffset: number;
        };
        /**
         * Person
         * @description A demo person (D12): whose access the page uses, not a signed-in account.
         */
        Person: {
            /** Personid */
            personId: string;
            /** Name */
            name: string;
            /** Groupids */
            groupIds: string[];
            /** Isadmin */
            isAdmin: boolean;
        };
        /** ProcessingStatus */
        ProcessingStatus: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            state: "processing";
        };
        /** Question */
        Question: {
            /** Text */
            text: string;
        };
        /** @enum {string} */
        QuestionType: "answerable" | "unanswerable";
        /** ReadyStatus */
        ReadyStatus: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            state: "ready";
        };
        /**
         * Refusal
         * @description The "I don't know" result.
         */
        Refusal: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            status: "unknown";
            question: components["schemas"]["Question"];
            /**
             * Reason
             * @description Why the closest passages were not enough.
             */
            reason: string;
            /** Closest */
            closest: components["schemas"]["Passage"][];
            trace: components["schemas"]["TraceSummary"];
        };
        /** RetrievedChunk */
        RetrievedChunk: {
            /**
             * Rank
             * @description 1 is the closest match.
             */
            rank: number;
            /**
             * Chunkid
             * Format: uuid
             */
            chunkId: string;
            /** Documenttitle */
            documentTitle: string;
            /** Page */
            page: number | null;
            /** Heading */
            heading: string | null;
            /**
             * Cited
             * @description The answer quotes this chunk.
             */
            cited: boolean;
        };
        /** Sentence */
        Sentence: {
            /** Text */
            text: string;
            /**
             * Markers
             * @description Markers of the citations that back this sentence.
             */
            markers: number[];
        };
        /** ServiceKey */
        ServiceKey: {
            /** Variable */
            variable: string;
            /** Service */
            service: string;
            /**
             * Isset
             * @description The value itself is never sent.
             */
            isSet: boolean;
        };
        /** Share */
        Share: {
            /** Hits */
            hits: number;
            /** Of */
            of: number;
        };
        /** SlackConnection */
        SlackConnection: {
            /** Connected */
            connected: boolean;
        };
        /**
         * SourcePassage
         * @description A chunk with the text around it, for reading a quote in context.
         */
        SourcePassage: {
            /**
             * Chunkid
             * Format: uuid
             */
            chunkId: string;
            /**
             * Documentid
             * Format: uuid
             */
            documentId: string;
            /** Documenttitle */
            documentTitle: string;
            documentKind: components["schemas"]["DocumentKind"];
            /**
             * Source
             * @description File name for an uploaded file, address for a help-centre or web page.
             */
            source: string;
            /** Page */
            page: number | null;
            /** Heading */
            heading: string | null;
            /** Before */
            before: string;
            /** Text */
            text: string;
            /** After */
            after: string;
        };
        /** @enum {string} */
        Stage: "embed" | "retrieve" | "generate" | "check";
        /** StageDetail */
        StageDetail: {
            stage: components["schemas"]["Stage"];
            /**
             * Model
             * @description Null for the steps that call no model.
             */
            model: string | null;
            /** Tokensin */
            tokensIn: number | null;
            /** Tokensout */
            tokensOut: number | null;
            /** Costusd */
            costUsd: number;
        };
        /**
         * StageLatency
         * @description Milliseconds spent in each step.
         */
        StageLatency: {
            /** Embed */
            embed: number;
            /** Retrieve */
            retrieve: number;
            /** Generate */
            generate: number;
            /** Check */
            check: number;
        };
        /**
         * SyncStatus
         * @description The latest sync of the help centre, since the API started.
         */
        SyncStatus: {
            /**
             * State
             * @enum {string}
             */
            state: "idle" | "running" | "done" | "failed";
            /** Newpages */
            newPages: number;
            /** Failedpages */
            failedPages: number;
            /**
             * Removedpages
             * @description Pages the sitemap no longer lists, now removed.
             */
            removedPages: number;
            /**
             * Reason
             * @description Why the sync failed.
             */
            reason: string | null;
            source: components["schemas"]["HelpCentreSource"];
        };
        /** TraceDetail */
        TraceDetail: {
            /** Costusd */
            costUsd: number;
            latencyMs: components["schemas"]["StageLatency"];
            /**
             * Traceid
             * Format: uuid
             */
            traceId: string;
            /**
             * Askedat
             * Format: date-time
             */
            askedAt: string;
            /** Question */
            question: string;
            channel: components["schemas"]["Channel"];
            outcome: components["schemas"]["TraceOutcome"];
            /** Stages */
            stages: components["schemas"]["StageDetail"][];
            /** Retrieved */
            retrieved: components["schemas"]["RetrievedChunk"][];
        };
        /** @enum {string} */
        TraceOutcome: "answered" | "unknown" | "error";
        /** @enum {string} */
        TracePeriod: "today" | "7d" | "30d";
        /** TraceRecord */
        TraceRecord: {
            /** Costusd */
            costUsd: number;
            latencyMs: components["schemas"]["StageLatency"];
            /**
             * Traceid
             * Format: uuid
             */
            traceId: string;
            /**
             * Askedat
             * Format: date-time
             */
            askedAt: string;
            /** Question */
            question: string;
            channel: components["schemas"]["Channel"];
            outcome: components["schemas"]["TraceOutcome"];
        };
        /**
         * TraceStats
         * @description Every channel but eval. Percentiles are the nearest rank, over questions that got a
         *     reply.
         */
        TraceStats: {
            /** Questions */
            questions: number;
            /** P50Ms */
            p50Ms: number | null;
            /** P95Ms */
            p95Ms: number | null;
            /** Averagecostusd */
            averageCostUsd: number | null;
            /** Totalcostusd */
            totalCostUsd: number;
            /**
             * Bucket
             * @enum {string}
             */
            bucket: "hour" | "day";
            /** Latency */
            latency: components["schemas"]["LatencyBucket"][];
        };
        /** TraceSummary */
        TraceSummary: {
            /** Costusd */
            costUsd: number;
            latencyMs: components["schemas"]["StageLatency"];
        };
        /** UploadResult */
        UploadResult: {
            /**
             * Documentid
             * Format: uuid
             */
            documentId: string;
            /**
             * Status
             * @description `ready` when the same text was already in the library.
             * @enum {string}
             */
            status: "ready" | "processing";
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /** @enum {string} */
        Verdict: "correct" | "partial" | "wrong";
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type About = components['schemas']['About'];
export type AccessDocument = components['schemas']['AccessDocument'];
export type AccessGroup = components['schemas']['AccessGroup'];
export type AccessOverview = components['schemas']['AccessOverview'];
export type Answer = components['schemas']['Answer'];
export type AnswerModel = components['schemas']['AnswerModel'];
export type AnswerSettings = components['schemas']['AnswerSettings'];
export type AnswerSettingsOverview = components['schemas']['AnswerSettingsOverview'];
export type ApiError = components['schemas']['ApiError'];
export type AskOverview = components['schemas']['AskOverview'];
export type AskRequest = components['schemas']['AskRequest'];
export type AskResult = components['schemas']['AskResult'];
export type BodyUploadDocuments = components['schemas']['Body_uploadDocuments'];
export type Channel = components['schemas']['Channel'];
export type Citation = components['schemas']['Citation'];
export type Connections = components['schemas']['Connections'];
export type DemoPeople = components['schemas']['DemoPeople'];
export type DocumentChunk = components['schemas']['DocumentChunk'];
export type DocumentGroups = components['schemas']['DocumentGroups'];
export type DocumentKind = components['schemas']['DocumentKind'];
export type DocumentStatus = components['schemas']['DocumentStatus'];
export type DocumentSummary = components['schemas']['DocumentSummary'];
export type EvalQuestionDetail = components['schemas']['EvalQuestionDetail'];
export type EvalQuote = components['schemas']['EvalQuote'];
export type EvalResult = components['schemas']['EvalResult'];
export type EvalRetrievedChunk = components['schemas']['EvalRetrievedChunk'];
export type EvalRun = components['schemas']['EvalRun'];
export type EvalRunDetail = components['schemas']['EvalRunDetail'];
export type EvalScores = components['schemas']['EvalScores'];
export type ExampleQuestion = components['schemas']['ExampleQuestion'];
export type Extent = components['schemas']['Extent'];
export type FailedStatus = components['schemas']['FailedStatus'];
export type HttpValidationError = components['schemas']['HTTPValidationError'];
export type Health = components['schemas']['Health'];
export type HelpCentreSource = components['schemas']['HelpCentreSource'];
export type LatencyBucket = components['schemas']['LatencyBucket'];
export type LibraryDocument = components['schemas']['LibraryDocument'];
export type Passage = components['schemas']['Passage'];
export type Person = components['schemas']['Person'];
export type ProcessingStatus = components['schemas']['ProcessingStatus'];
export type Question = components['schemas']['Question'];
export type QuestionType = components['schemas']['QuestionType'];
export type ReadyStatus = components['schemas']['ReadyStatus'];
export type Refusal = components['schemas']['Refusal'];
export type RetrievedChunk = components['schemas']['RetrievedChunk'];
export type Sentence = components['schemas']['Sentence'];
export type ServiceKey = components['schemas']['ServiceKey'];
export type Share = components['schemas']['Share'];
export type SlackConnection = components['schemas']['SlackConnection'];
export type SourcePassage = components['schemas']['SourcePassage'];
export type Stage = components['schemas']['Stage'];
export type StageDetail = components['schemas']['StageDetail'];
export type StageLatency = components['schemas']['StageLatency'];
export type SyncStatus = components['schemas']['SyncStatus'];
export type TraceDetail = components['schemas']['TraceDetail'];
export type TraceOutcome = components['schemas']['TraceOutcome'];
export type TracePeriod = components['schemas']['TracePeriod'];
export type TraceRecord = components['schemas']['TraceRecord'];
export type TraceStats = components['schemas']['TraceStats'];
export type TraceSummary = components['schemas']['TraceSummary'];
export type UploadResult = components['schemas']['UploadResult'];
export type ValidationError = components['schemas']['ValidationError'];
export type Verdict = components['schemas']['Verdict'];
export type $defs = Record<string, never>;
export interface operations {
    ask: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
                /** @description A random id for the browser. In demo mode, its traces are the ones shown. */
                "X-Visitor-Id"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AskRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AskResult"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
        };
    };
    getSourcePassage: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path: {
                chunk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourcePassage"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    listTraces: {
        parameters: {
            query?: {
                period?: components["schemas"]["TracePeriod"] | null;
                /** @description Leave out for every channel but eval. */
                channel?: components["schemas"]["Channel"] | null;
                limit?: number;
                /** @description IANA time zone that days and hours are counted in. */
                tz?: string;
            };
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
                /** @description A random id for the browser. In demo mode, its traces are the ones shown. */
                "X-Visitor-Id"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TraceRecord"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getTraceSummary: {
        parameters: {
            query: {
                period: "today" | "7d" | "30d";
                /** @description IANA time zone that days and hours are counted in. */
                tz?: string;
            };
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
                /** @description A random id for the browser. In demo mode, its traces are the ones shown. */
                "X-Visitor-Id"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TraceStats"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getTrace: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
                /** @description A random id for the browser. In demo mode, its traces are the ones shown. */
                "X-Visitor-Id"?: string | null;
            };
            path: {
                trace_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TraceDetail"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getAskOverview: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AskOverview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    listDocuments: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LibraryDocument"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    uploadDocuments: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_uploadDocuments"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UploadResult"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
        };
    };
    getFirstChunks: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DocumentChunk"][];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getSource: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HelpCentreSource"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getSyncStatus: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SyncStatus"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    syncSource: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SyncStatus"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
        };
    };
    listEvalRuns: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EvalRun"][];
                };
            };
        };
    };
    getEvalRun: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EvalRunDetail"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getEvalQuestion: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
                question_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EvalQuestionDetail"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getAnswerSettings: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnswerSettingsOverview"];
                };
            };
        };
    };
    saveAnswerSettings: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AnswerSettings"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnswerSettings"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getAbout: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["About"];
                };
            };
        };
    };
    getConnections: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Connections"];
                };
            };
        };
    };
    listPeople: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DemoPeople"];
                };
            };
        };
    };
    getAccess: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AccessOverview"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    setDocumentGroups: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path: {
                document_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DocumentGroups"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AccessDocument"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    getSearchableDocuments: {
        parameters: {
            query?: never;
            header?: {
                /** @description The demo person to ask as (not sign-in). Without it, the default one. */
                "X-Demo-Person"?: string | null;
            };
            path: {
                person_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": string[];
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiError"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    health_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
        };
    };
}
