import pytest
from sampling_trial import trial
import sampling_trial
@pytest.mark.parametrize('m',['refbase','reffastpac','reffastsprt','pac','sprt'])
def test_new_communication(tmp_path,monkeypatch,m):
    monkeypatch.setattr(sampling_trial,'out',tmp_path)
    a=trial(('random',11,m))
    assert a['open_errors']==0
    assert (a['sample_draws']>0)==(m!='refbase')
    assert a['records']<=400
    assert a['delivered_messages']<=360
