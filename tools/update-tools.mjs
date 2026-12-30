// Linux release job only. User-selected tools and local installs are never changed.
import { execFileSync } from 'node:child_process'
import { readFileSync, writeFileSync } from 'node:fs'

const get = url => execFileSync('curl', ['-fsSL','--retry','3','--max-time','25',url], { encoding:'utf8', maxBuffer: 8*1024*1024 })
const read = path => readFileSync(path,'utf8')
const versions = new Map()
function npm(name) {
  if (!versions.has(name)) {
    const data = execFileSync('npm', ['view',name,'versions','--json'], { encoding: 'utf8' })
    versions.set(name, JSON.parse(data))
  }
  return versions.get(name)
}

export function update(latest) {
  const pick = (pin, tags) => latest('v'+pin,tags.map(v=>'v'+v)).slice(1)
  const binaries = read('tools/binaries.lock').trim().split('\n').map(line => {
    const [name,pin] = line.split(' ')
    const { release } = JSON.parse(get('https://anoma.ly/release/'+name+'/cli/stable.json'))
    const next = pick(pin,[release.version])
    if (next === pin || release.rollout_percent !== 100) return line
    const hashes = ['linux-x64-baseline','linux-x64','macos-arm64','linux-arm64'].map(target => {
      const hash = release.targets[target]?.sha256
      if (!/^[0-9a-f]{64}$/.test(hash)) throw Error('Missing checksum for '+name+' '+target)
      return hash
    })
    return [name,next,...hashes].join(' ')
  })
  const clients = read('tools/clients.lock').trim().split('\n').map(line => {
    const [name,pin] = line.split(' ')
    const versions = name.includes('PLATFORM') ?
      npm(name.replace('PLATFORM','linux-x64')).filter(v=>
        ['linux-arm64','darwin-arm64'].every(host=>npm(name.replace('PLATFORM',host)).includes(v))) : npm(name)
    return name+' '+pick(pin,versions)
  })
  const catalog = read('extensions/catalog.json').split('\n')
  for (const [id,item] of Object.entries(JSON.parse(catalog.join('\n')))) {
    const {source,version,extra=[]} = item
    if (item.sha256 || source === 'blood') continue
    const line = catalog.findIndex(s => s.startsWith('  "' + id + '":'))
    if (line < 0) throw Error('Unknown catalog format')
    let next
    if (source === 'gopls') {
      next = latest('v'+version,get('https://proxy.golang.org/golang.org/x/tools/gopls/@v/list').split('\n')).slice(1)
    } else if (source === 'ruby-lsp') {
      const all = JSON.parse(get('https://rubygems.org/api/v1/versions/ruby-lsp.json'))
      next = pick(version,all.filter(v=>!v.prerelease).map(v=>v.number))
    } else next = pick(version,npm(source))
    catalog[line] = catalog[line].replace('"version":"'+version+'"','"version":"'+next+'"')
    for (const spec of extra) {
      const name = spec.slice(0,spec.lastIndexOf('@'))
      const pin = spec.slice(spec.lastIndexOf('@')+1)
      catalog[line] = catalog[line].replace(spec,name+'@'+pick(pin,npm(name)))
    }
  }
  writeFileSync('extensions/catalog.json',catalog.join('\n'))
  writeFileSync('tools/binaries.lock',binaries.join('\n')+'\n')
  writeFileSync('tools/clients.lock',clients.join('\n')+'\n')
  return ['extensions/catalog.json','tools/binaries.lock','tools/clients.lock']
}
