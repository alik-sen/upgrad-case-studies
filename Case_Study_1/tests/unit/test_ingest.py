from src.ingest import chunk_corpus, chunk_doc, extract_identifiers, load_docs, profile


def _cfg():
    from src.index import load_config
    return load_config()


def test_corpus_size_and_tiers():
    docs = load_docs()
    assert 110 <= len(docs) <= 130
    assert {d.meta["tier"] for d in docs} == {"public", "internal"}
    assert {d.meta["source_type"] for d in docs} == {"manual", "wiki", "ticket"}


def test_manual_chunks_split_on_subsections_and_keep_steps_intact():
    cfg = _cfg()
    doc = next(d for d in load_docs() if d.id == "MAN-R200-RESET-2.3")
    chunks = chunk_doc(doc, cfg)
    reset = [c for c in chunks if "Factory reset steps" in c.section]
    assert len(reset) == 1
    for n in "1234":                       # all numbered steps in ONE chunk
        assert f"{n}. " in reset[0].text


def test_each_error_entry_is_its_own_chunk():
    doc = next(d for d in load_docs() if d.id == "MAN-R200-ERR-2.3")
    chunks = chunk_doc(doc, _cfg())
    err = [c for c in chunks if c.section.startswith("Error E-")]
    assert len(err) == 6
    for c in err:                          # an entry never mixes two error codes
        assert len(set(extract_identifiers(c.text.split("\n", 1)[1])["codes"])) <= 1


def test_wiki_chunks_respect_headers_and_ticket_is_single_chunk():
    docs = {d.id: d for d in load_docs()}
    w = chunk_doc(docs["WIKI-R200-E-4021"], _cfg())
    assert all(c.text.startswith("[") for c in w) and 1 <= len(w) <= 3
    t = chunk_doc(docs["TICKET-R200-T0"], _cfg())
    assert len(t) == 1 and "Resolution summary" in t[0].text


def test_metadata_on_every_chunk_and_no_empty_or_oversize():
    cfg = _cfg()
    chunks = chunk_corpus(load_docs(), cfg)
    limit = max(cfg["chunking"][k] for k in ("manual_max_chars", "wiki_max_chars", "ticket_max_chars")) + 300
    for c in chunks:
        assert c.text.strip() and len(c.text) <= limit
        for k in ("tier", "product", "doc_version", "source_type", "date"):
            assert c.meta.get(k)


def test_identifier_extraction():
    ids = extract_identifiers("NW-R200-EU shows E-4021 on firmware 2.3 and L-1042")
    assert ids["codes"] == ["E-4021", "L-1042"] and ids["skus"] == ["NW-R200-EU"] and ids["versions"] == ["2.3"]


def test_profile_reports_all_types():
    docs = load_docs()
    p = profile(docs, chunk_corpus(docs, _cfg()))
    assert set(p["by_type"]) == {"manual", "wiki", "ticket"} and p["error_codes"] == 24
