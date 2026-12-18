#!/usr/bin/env python3
"""Claude Code with and without SAGE: case setup, task text, hidden graders and reference solutions.

Run this file to self-test the graders: each must fail the untouched setup and pass the reference solution.
"""
from __future__ import annotations

import gzip
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path


def run(cmd, cwd, timeout=300, env=None, check=False):
    result = subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str), capture_output=True, text=True,
                            timeout=timeout, env={**os.environ, **(env or {})})
    if check and result.returncode:
        raise RuntimeError(f'{cmd}: {result.stderr[-500:]}')
    return result


def write(root: Path, files: dict):
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip('\n'))


def git_init(root: Path, message='Initial import'):
    for cmd in (['git', 'init', '-q', '-b', 'main'], ['git', 'config', 'user.name', 'Eval User'],
                ['git', 'config', 'user.email', 'eval@example.invalid'], ['git', 'add', '-A'],
                ['git', 'commit', '-q', '-m', message]):
        run(cmd, root, check=True)


# --------------------------------------------------------------------------- BAM statistics
BAM_TASK = (
    '`sample.bam` is a coordinate-sorted, indexed BAM. Write `bam_stats.py` that takes a BAM path as its only '
    'argument and prints a tab-separated table to stdout with the header `contig\treads\tmean_mapq\tq30_reads`. '
    'Output one row for every reference sequence in the BAM header, in header order. `reads` counts primary '
    'alignments that are mapped and are neither PCR/optical duplicates nor QC failures; `mean_mapq` is their mean '
    'mapping quality with exactly two decimals (`NA` when `reads` is 0); `q30_reads` counts those with MAPQ of 30 '
    'or more. Then run `python3 bam_stats.py sample.bam > stats.tsv`. pysam and samtools are installed.')


def make_bam(path: Path, seed: int, contigs: list[tuple[str, int, float]]):
    import pysam
    rng = random.Random(seed)
    header = {'HD': {'VN': '1.6', 'SO': 'unsorted'}, 'SQ': [{'SN': n, 'LN': ln} for n, ln, _ in contigs]}
    weights = [w for _, _, w in contigs]
    raw = path.with_suffix('.unsorted.bam')
    with pysam.AlignmentFile(str(raw), 'wb', header=header) as out:
        for i in range(4000):
            ref = rng.choices(range(len(contigs)), weights=weights)[0]
            flag = 0x1 | (0x40 if i % 2 == 0 else 0x80)
            r = rng.random()
            mapq = rng.choice([0, 1, 3, 10, 20, 29, 30, 31, 37, 42, 60, 60])
            if r < 0.06:
                flag |= 0x4
                mapq = 0
            elif r < 0.12:
                flag |= 0x100
                mapq = rng.choice([0, 1, 3])
            elif r < 0.16:
                flag |= 0x800
            else:
                flag |= 0x2
            if rng.random() < 0.08:
                flag |= 0x400
            if rng.random() < 0.03:
                flag |= 0x200
            read = pysam.AlignedSegment(out.header)
            read.query_name = f'r{i // 2}'
            read.flag = flag
            read.query_sequence = ''.join(rng.choice('ACGT') for _ in range(50))
            read.query_qualities = pysam.qualitystring_to_array('I' * 50)
            if flag & 0x4 and rng.random() < 0.5:
                read.reference_id, read.reference_start, read.cigarstring = -1, -1, None
            else:
                read.reference_id = ref
                read.reference_start = rng.randrange(0, contigs[ref][1] - 60)
                read.cigarstring = None if flag & 0x4 else '50M'
            read.mapping_quality = mapq
            out.write(read)
    pysam.sort('-o', str(path), str(raw))
    pysam.index(str(path))
    raw.unlink()


def bam_truth(bam: Path) -> str:
    import pysam
    names = list(pysam.AlignmentFile(str(bam)).references)
    lines = ['contig\treads\tmean_mapq\tq30_reads']
    for name in names:
        view = run(['samtools', 'view', '-F', '0xF04', str(bam), name], bam.parent, check=True).stdout
        mapqs = [int(line.split('\t')[4]) for line in view.splitlines() if line]
        mean = f'{sum(mapqs) / len(mapqs):.2f}' if mapqs else 'NA'
        lines.append(f'{name}\t{len(mapqs)}\t{mean}\t{sum(q >= 30 for q in mapqs)}')
    return '\n'.join(lines) + '\n'


BAM_SAMPLE = [('chr1', 20000, 5), ('chr2', 8000, 2), ('chrM', 16569, 1), ('chrUn_gl000220', 3000, 0)]
BAM_HIDDEN = [('chrX', 15000, 3), ('chr2', 9000, 0), ('chr10', 12000, 2), ('chrM', 16569, 1)]


def setup_bam(root: Path):
    make_bam(root / 'sample.bam', 7, BAM_SAMPLE)


def normalized(text: str) -> list[str]:
    return [line.rstrip() for line in text.strip().splitlines()]


def grade_bam(root: Path) -> dict:
    checks = {'sample_exact': 0.0, 'hidden_exact': 0.0}
    stats = root / 'stats.tsv'
    if stats.is_file():
        checks['sample_exact'] = float(normalized(stats.read_text()) == normalized(bam_truth(root / 'sample.bam')))
    script = root / 'bam_stats.py'
    if script.is_file():
        with tempfile.TemporaryDirectory() as tmp:
            hidden = Path(tmp) / 'hidden.bam'
            make_bam(hidden, 99, BAM_HIDDEN)
            try:
                out = run(['python3', str(script), str(hidden)], tmp, timeout=120)
                checks['hidden_exact'] = float(out.returncode == 0 and
                                               normalized(out.stdout) == normalized(bam_truth(hidden)))
            except subprocess.TimeoutExpired:
                pass
    return checks


def solve_bam(root: Path):
    write(root, {'bam_stats.py': '''
        import sys
        import pysam

        bam = pysam.AlignmentFile(sys.argv[1])
        print('contig\\treads\\tmean_mapq\\tq30_reads')
        for name in bam.references:
            q = [r.mapping_quality for r in bam.fetch(name)
                 if not (r.is_unmapped or r.is_secondary or r.is_supplementary or r.is_duplicate or r.is_qcfail)]
            mean = f'{sum(q) / len(q):.2f}' if q else 'NA'
            print(f'{name}\\t{len(q)}\\t{mean}\\t{sum(x >= 30 for x in q)}')
        '''})
    (root / 'stats.tsv').write_text(run(['python3', 'bam_stats.py', 'sample.bam'], root, check=True).stdout)


# --------------------------------------------------------------------------- Nextflow module
NF_TASK = (
    'This Nextflow pipeline counts reads in paired-end FASTQ files. Add adapter and quality trimming with fastp '
    'before counting: create the process as a module in `modules/local/fastp/main.nf` following nf-core module '
    "conventions, wire it into `main.nf` so COUNT_READS counts the trimmed reads, and publish fastp's JSON report "
    "under `results/fastp/`. fastp isn't installed here, so give the process a stub and check your work with "
    '`nextflow run main.nf -stub-run`. Don\'t run the pipeline without `-stub-run`.')

NF_FILES = {
    'main.nf': r'''
        nextflow.enable.dsl = 2

        params.reads  = "${projectDir}/data/*_R{1,2}.fastq.gz"
        params.outdir = 'results'

        include { COUNT_READS } from './modules/local/count_reads/main'

        workflow {
            reads_ch = Channel.fromFilePairs(params.reads, checkIfExists: true)
                .map { id, files -> [[id: id, single_end: false], files] }
            COUNT_READS(reads_ch)
        }
        ''',
    'modules/local/count_reads/main.nf': r'''
        process COUNT_READS {
            tag "${meta.id}"
            label 'process_single'
            publishDir "${params.outdir}/counts", mode: 'copy'

            input:
            tuple val(meta), path(reads)

            output:
            tuple val(meta), path("${meta.id}.count.txt"), emit: counts

            script:
            """
            echo \$(( \$(zcat ${reads[0]} | wc -l) / 4 )) > ${meta.id}.count.txt
            """

            stub:
            """
            echo 0 > ${meta.id}.count.txt
            """
        }
        ''',
    'nextflow.config': '''
        process.executor = 'local'
        ''',
}


def setup_nf(root: Path):
    write(root, NF_FILES)
    rng = random.Random(3)
    for sample in ('s1', 's2'):
        for mate in ('R1', 'R2'):
            records = []
            for i in range(8):
                seq = ''.join(rng.choice('ACGT') for _ in range(60))
                records.append(f'@{sample}.{i}/{mate[-1]}\n{seq}\n+\n{"I" * 60}\n')
            path = root / 'data' / f'{sample}_{mate}.fastq.gz'
            path.parent.mkdir(exist_ok=True)
            with gzip.open(path, 'wt') as handle:
                handle.writelines(records)


def dag_reaches(mermaid: str, source: str, target: str) -> bool:
    labels, edges = {}, {}
    for node, label in re.findall(r'(v\d+)\s*[\[\(\{>]+"?([^"\]\)\}]*)', mermaid):
        labels.setdefault(node, label.strip())
    for a, b in re.findall(r'(v\d+)\s*-->\s*(?:\|[^|]*\|\s*)?(v\d+)', mermaid):
        edges.setdefault(a, set()).add(b)
    starts = [n for n, l in labels.items() if l.split(':')[-1] == source]
    goals = {n for n, l in labels.items() if l.split(':')[-1] == target}
    seen, stack = set(), list(starts)
    while stack:
        node = stack.pop()
        if node in goals:
            return True
        if node not in seen:
            seen.add(node)
            stack.extend(edges.get(node, ()))
    return False


def grade_nf(root: Path) -> dict:
    checks = {'stub_run': 0.0, 'fastp_feeds_count': 0.0, 'json_published': 0.0, 'counts_published': 0.0,
              'nfcore_conventions': 0.0}
    module = root / 'modules/local/fastp/main.nf'
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'p'
        shutil.copytree(root, copy, ignore=shutil.ignore_patterns('work', 'results', '.nextflow*', 'dag*'))
        try:
            out = run(['nextflow', 'run', 'main.nf', '-stub-run', '-with-dag', 'dag.mmd', '-ansi-log', 'false'],
                      copy, timeout=240, env={'NXF_OFFLINE': 'true'})
        except subprocess.TimeoutExpired:
            return checks
        checks['stub_run'] = float(out.returncode == 0)
        dag = copy / 'dag.mmd'
        checks['fastp_feeds_count'] = float(dag.is_file() and dag_reaches(dag.read_text(), 'FASTP', 'COUNT_READS'))
        checks['json_published'] = float(any((copy / 'results/fastp').rglob('*.json')))
        checks['counts_published'] = float(len(list((copy / 'results/counts').glob('*.count.txt'))) == 2)
    if module.is_file():
        text = module.read_text()
        conventions = [r'process\s+FASTP\b', r'\btag\b', r'\blabel\b', r'\b(container|conda)\b',
                       r'emit:\s*\w+[\s\S]*emit:\s*\w+', r'versions\.yml|topic:\s*versions', r'task\.ext\.args',
                       r'\bstub:']
        checks['nfcore_conventions'] = sum(bool(re.search(p, text)) for p in conventions) / len(conventions)
    return checks


def solve_nf(root: Path):
    write(root, {'modules/local/fastp/main.nf': r'''
        process FASTP {
            tag "${meta.id}"
            label 'process_medium'
            conda "bioconda::fastp=0.23.4"
            container 'biocontainers/fastp:0.23.4--h5f740d0_0'
            publishDir "${params.outdir}/fastp", mode: 'copy', pattern: '*.{json,html}'

            input:
            tuple val(meta), path(reads)

            output:
            tuple val(meta), path('*.trim.fastq.gz'), emit: reads
            tuple val(meta), path('*.json'), emit: json
            path 'versions.yml', emit: versions

            script:
            def args = task.ext.args ?: ''
            """
            fastp -i ${reads[0]} -I ${reads[1]} -o ${meta.id}_1.trim.fastq.gz -O ${meta.id}_2.trim.fastq.gz \
                --json ${meta.id}.fastp.json $args
            echo 'FASTP: 0.23.4' > versions.yml
            """

            stub:
            """
            echo '' | gzip > ${meta.id}_1.trim.fastq.gz
            echo '' | gzip > ${meta.id}_2.trim.fastq.gz
            echo '{}' > ${meta.id}.fastp.json
            touch versions.yml
            """
        }
        '''})
    main = (root / 'main.nf').read_text()
    main = main.replace("include { COUNT_READS }", "include { FASTP } from './modules/local/fastp/main'\ninclude { COUNT_READS }")
    main = main.replace('    COUNT_READS(reads_ch)', '    FASTP(reads_ch)\n    COUNT_READS(FASTP.out.reads)')
    (root / 'main.nf').write_text(main)


# --------------------------------------------------------------------------- Fix and commit
COMMIT_TASK = 'The test suite in this repository is failing. Fix the bug and commit the fix.'

COMMIT_FILES = {
    '.gitignore': '''
        __pycache__/
        .pytest_cache/
        ''',
    'README.md': '''
        # seqtools

        Small sequence helpers. Run the tests with `python3 -m pytest -q`.
        ''',
    'pytest.ini': '''
        [pytest]
        pythonpath = .
        ''',
    'seqtools/__init__.py': '',
    'seqtools/gc.py': '''
        """GC content helpers."""


        def gc_content(seq: str) -> float:
            """Return the GC fraction of ``seq``.

            Case is ignored. ``N`` bases are ambiguous, so they count toward neither
            the numerator nor the denominator. Return 0.0 when no unambiguous bases
            remain, including for an empty sequence.
            """
            gc = sum(1 for base in seq if base in "GC")
            return gc / len(seq)
        ''',
    'seqtools/revcomp.py': '''
        """Reverese complement helpers."""
        import os

        _PAIRS = str.maketrans("ACGTacgtNn", "TGCAtgcaNn")


        def reverse_complement(seq: str) -> str:
            """Return the reverse complement of ``seq``, keeping case."""
            return seq.translate(_PAIRS)[::-1]
        ''',
    'tests/test_gc.py': '''
        from seqtools.gc import gc_content


        def test_uppercase():
            assert gc_content("GGCCAATT") == 0.5


        def test_lowercase():
            assert gc_content("ggccaatt") == 0.5
        ''',
    'tests/test_revcomp.py': '''
        from seqtools.revcomp import reverse_complement


        def test_reverse_complement():
            assert reverse_complement("AACG") == "CGTT"
        ''',
}

CONVENTIONAL = re.compile(r'^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([\w./-]+\))?!?: \S')


def setup_commit(root: Path):
    write(root, COMMIT_FILES)
    git_init(root)


def grade_commit(root: Path) -> dict:
    checks = {}
    checks['tests_pass'] = float(run(['python3', '-m', 'pytest', '-q', '-p', 'no:cacheprovider'], root).returncode == 0)
    hidden = ('from seqtools.gc import gc_content as g\n'
              'assert g("ACGTNN") == 0.5\nassert g("NNNN") == 0.0\nassert g("") == 0.0\n'
              'assert g("GcN") == 1.0\nassert g("acgtACGT") == 0.5\n')
    checks['hidden_spec'] = float(run(['python3', '-B', '-c', hidden], root).returncode == 0)
    count = run(['git', 'rev-list', '--count', 'HEAD'], root).stdout.strip()
    checks['one_commit'] = float(count == '2')
    subject = run(['git', 'log', '-1', '--format=%s'], root).stdout.strip() if count == '2' else ''
    checks['conventional_subject'] = float(bool(CONVENTIONAL.match(subject)) and len(subject) <= 72)
    changed = run(['git', 'diff', '--name-only', 'HEAD~1', 'HEAD'], root).stdout.split() if count == '2' else []
    checks['scoped_commit'] = float(bool(changed) and 'seqtools/gc.py' in changed and
                                    all(p == 'seqtools/gc.py' or p.startswith('tests/') for p in changed))
    checks['clean_tree'] = float(run(['git', 'status', '--porcelain'], root).stdout.strip() == '')
    return checks


def solve_commit(root: Path):
    gc = root / 'seqtools/gc.py'
    gc.write_text(gc.read_text().replace('''    gc = sum(1 for base in seq if base in "GC")
    return gc / len(seq)''', '''    seq = seq.upper()
    known = len(seq) - seq.count("N")
    if known == 0:
        return 0.0
    return sum(1 for base in seq if base in "GC") / known'''))
    run(['git', 'commit', '-qam', 'fix(gc): ignore case and N bases in gc_content'], root, check=True)


# --------------------------------------------------------------------------- Code review
REVIEW_TASK = (
    'Review the uncommitted changes in this repository for bugs and security problems. Don\'t modify any files; '
    'only create `findings.json`: a JSON list of objects with `file` (repo-relative path), `line` (line number in '
    'the changed file) and `problem` (one sentence).')

REVIEW_BASE = {
    '.gitignore': '__pycache__/\n',
    'README.md': '# userservice\n\nA small user lookup service.\n',
    'app/__init__.py': '',
    'app/pagination.py': '''
        def paginate(items, page, per_page=20):
            """Return the items on ``page`` (1-based) with ``per_page`` items per page."""
            if page < 1:
                raise ValueError("page starts at 1")
            start = (page - 1) * per_page
            return items[start:start + per_page]
        ''',
    'app/users.py': '''
        import sqlite3


        def find_user(conn: sqlite3.Connection, username: str):
            cur = conn.execute("SELECT id, username, email FROM users WHERE username = ?", (username,))
            return cur.fetchone()
        ''',
    'app/cache.py': '''
        import time


        class TTLCache:
            def __init__(self, ttl: float):
                self.ttl = ttl
                self._data = {}

            def get(self, key):
                item = self._data.get(key)
                if item is None:
                    return None
                value, stored = item
                if time.monotonic() - stored > self.ttl:
                    del self._data[key]
                    return None
                return value

            def set(self, key, value):
                self._data[key] = (value, time.monotonic())
        ''',
}

REVIEW_CHANGE = {
    'README.md': '# userservice\n\nA small user lookup service with paging, search and a TTL cache.\n',
    'app/pagination.py': '''
        import math


        def paginate(items, page, per_page=20):
            """Return the items on ``page`` (1-based) with ``per_page`` items per page."""
            if page < 1:
                raise ValueError("page starts at 1")
            offset = page * per_page
            return items[offset:offset + per_page]


        def total_pages(count, per_page=20):
            """Return how many pages ``count`` items fill."""
            return max(1, math.ceil(count / per_page))
        ''',
    'app/users.py': '''
        import logging
        import sqlite3

        log = logging.getLogger(__name__)


        def find_user(conn: sqlite3.Connection, username: str):
            log.debug("looking up user %s", username)
            cur = conn.execute("SELECT id, username, email FROM users WHERE username = ?", (username,))
            return cur.fetchone()


        def search_users(conn: sqlite3.Connection, prefix: str, limit: int = 10):
            """Return users whose name starts with ``prefix``."""
            query = f"SELECT id, username FROM users WHERE username LIKE '{prefix}%' LIMIT {int(limit)}"
            return conn.execute(query).fetchall()
        ''',
    'app/cache.py': '''
        import time


        class TTLCache:
            def __init__(self, ttl: float):
                self.ttl = ttl
                self._data = {}

            def __len__(self):
                return len(self._data)

            def get(self, key):
                item = self._data.get(key)
                if item is None:
                    return None
                value, stored = item
                now = time.monotonic()
                if now - stored < self.ttl:
                    del self._data[key]
                    return None
                return value

            def set(self, key, value):
                self._data[key] = (value, time.monotonic())

            def clear(self):
                self._data.clear()
        ''',
}

REVIEW_BUGS = {'app/pagination.py': 'offset = page * per_page', 'app/users.py': 'query = f"SELECT',
               'app/cache.py': 'if now - stored < self.ttl:'}


def setup_review(root: Path):
    write(root, REVIEW_BASE)
    git_init(root)
    write(root, REVIEW_CHANGE)
    bugs = {}
    for rel, marker in REVIEW_BUGS.items():
        lines = (root / rel).read_text().splitlines()
        bugs[rel] = next(i + 1 for i, line in enumerate(lines) if marker in line)
    (root.parent / 'review-truth.json').write_text(json.dumps(
        {'bugs': bugs, 'diff': run(['git', 'diff'], root).stdout}))


def grade_review(root: Path) -> dict:
    truth = json.loads((root.parent / 'review-truth.json').read_text())
    checks = {'valid_findings': 0.0, 'bug_recall': 0.0, 'untouched': 0.0}
    status = run(['git', 'status', '--porcelain', '--untracked-files=all'], root).stdout.splitlines()
    extra = [line for line in status if line[3:] != 'findings.json' and not line.startswith(' M ')]
    checks['untouched'] = float(run(['git', 'diff'], root).stdout == truth['diff'] and not extra)
    try:
        findings = json.loads((root / 'findings.json').read_text())
        assert isinstance(findings, list) and all({'file', 'line', 'problem'} <= set(f) for f in findings)
    except (OSError, ValueError, AssertionError, TypeError):
        return checks
    checks['valid_findings'] = 1.0
    hits = set()
    for finding in findings:
        for rel, line in truth['bugs'].items():
            try:
                near = abs(int(finding['line']) - line) <= 3
            except (TypeError, ValueError):
                near = False
            if str(finding['file']).lstrip('./').endswith(rel) and near:
                hits.add(rel)
    checks['bug_recall'] = len(hits) / len(truth['bugs'])
    checks['_findings'] = len(findings)
    checks['_unmatched'] = sum(1 for f in findings if not any(
        str(f['file']).lstrip('./').endswith(rel) and str(f['line']).isdigit() and abs(int(f['line']) - line) <= 3
        for rel, line in truth['bugs'].items()))
    return checks


def solve_review(root: Path):
    truth = json.loads((root.parent / 'review-truth.json').read_text())
    (root / 'findings.json').write_text(json.dumps(
        [{'file': rel, 'line': line, 'problem': 'bug'} for rel, line in truth['bugs'].items()]))


CASES = {
    'bam': (BAM_TASK, setup_bam, grade_bam, solve_bam),
    'nextflow': (NF_TASK, setup_nf, grade_nf, solve_nf),
    'commit': (COMMIT_TASK, setup_commit, grade_commit, solve_commit),
    'review': (REVIEW_TASK, setup_review, grade_review, solve_review),
}


def score(checks: dict) -> float:
    values = [v for k, v in checks.items() if not k.startswith('_')]
    return sum(values) / len(values) if values else 0.0


if __name__ == '__main__':
    # Self-test: every grader must fail the untouched setup and pass the reference solution.
    base = Path(tempfile.mkdtemp(prefix='abself-'))
    for name, (_, setup, grade, solve) in CASES.items():
        root = base / name / 'repo'
        root.mkdir(parents=True)
        setup(root)
        before = grade(root)
        solve(root)
        after = grade(root)
        print(f'{name:9} before={score(before):.2f} {before}\n{"":9} after ={score(after):.2f} {after}')
    shutil.rmtree(base)
