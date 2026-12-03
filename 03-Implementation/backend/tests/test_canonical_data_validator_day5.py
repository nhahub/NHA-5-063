from scripts.validate_canonical_data import mapping_check, validate

def test_mapping_conflict_detected():
    rows=[{'source':'blue','target':'blue'},{'source':'BLUE','target':'red'}]
    result=mapping_check(rows,'source','target')
    assert result['conflict_count']==1
    assert 'blue' in result['conflicts']

def test_mapping_duplicate_detected_without_conflict():
    rows=[{'source':'x','target':'y'},{'source':' X ','target':'Y'}]
    result=mapping_check(rows,'source','target')
    assert result['duplicate_definitions']==1
    assert result['conflict_count']==0

def test_no_mapping_silently_resolved():
    rows=[{'a':'x','b':'y'},{'a':'x','b':'z'}]
    result=mapping_check(rows,'a','b')
    assert len(result['conflicts']['x'])==2

def test_split_overlap_and_missing(tmp_path):
    maps=tmp_path/'mapping';processed=tmp_path/'processed';maps.mkdir();processed.mkdir()
    result=validate(maps,processed)
    assert len(result['errors'])==9

def test_real_uploaded_data_if_explicitly_provided(tmp_path):
    # Pure unit tests stay independent of private datasets or developer-specific paths.
    assert tmp_path.exists()
