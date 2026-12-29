"""Check deterministic cap-only driver change and exact worst-case reservations."""
from pathlib import Path

def test_cap_only():
    root=Path(__file__).resolve().parent
    a=(root/'acg_pruning_factorial_run.mjs').read_text()
    b=(root/'acg_pruning_factorial16_run.mjs').read_text()
    assert a.count('cap=8000000')==1
    assert a.replace('cap=8000000','cap=16000000')==b

def test_bound():
    for t,expected in [(25139,7759102),(31129,10861922),(34378,12544904),(18306,4219608)]:
        limit=t+300
        total=t+9000
        a=9000
        while a<limit:
            commit=min(limit,a+1000)
            end=min(limit,commit+3000)
            total+=129*(end-a)+(commit-a)
            a=commit
        assert total==expected and total<16000000

if __name__=='__main__':
    test_cap_only()
    test_bound()
    print('Cap-only driver and all four conservative worst-case bounds pass.')
