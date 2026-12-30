import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { execFileSync } from 'node:child_process'

const read = path => readFileSync(path, 'utf8')
const rows = path => read(path).trim().split('\n').map(row => row.split(/\s+/))
const tools = rows('tools/bundled.lock')
const compiler = path => read(path).match(/toolchain: "([\d.]+)"/)[1]

test('every build has one verified archive per host', () => {
  const native = compiler('package.blood')
  assert.equal(compiler('experiments/worker/package.blood'), native)
  const names = rows('tools/blood.sha256').map(([sha,name]) => {
    assert.match(sha,/^[a-f0-9]{64}$/)
    return name
  })
  for (const version of new Set([native,...tools.map(tool => tool[3])])) {
    for (const host of ['linux-x86_64','linux-arm64','macos-arm64']) {
      assert.equal(names.filter(name => name === 'blood-'+version+'-'+host+'.tar.gz').length,1)
    }
  }
})

test('editor tools pin the baseline, AVX2, Apple Silicon and Linux ARM64 archives', () => {
  for (const [name, version, ...hashes] of rows('tools/binaries.lock')) {
    assert.equal(hashes.length, 4, name+' '+version)
    for (const hash of hashes) assert.match(hash, /^[a-f0-9]{64}$/)
  }
})

test('both bundled programs report the locked release', () => {
  assert.deepEqual(tools.map(t=>t[0]).sort(), ['braki','drip.blood'])
  for (const [repo,tag,commit] of tools) {
    assert.match(commit,/^[0-9a-f]{40}$/)
    assert.match(tag,/^v\d+\.\d+\.\d+-dev$/)
    const name = repo.split('.')[0]
    const reported = execFileSync('.blood/bin/'+name,['--version'],{encoding:'utf8'}).trim()
    assert.equal(reported,name+' '+tag.slice(1))
  }
})
