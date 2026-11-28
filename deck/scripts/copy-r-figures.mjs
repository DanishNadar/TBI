// Copies the knitted R Markdown figures into public/r/<report>/ so the appendix slides can show them
import { cpSync, mkdirSync, readdirSync, existsSync, rmSync } from 'node:fs'
import { join } from 'node:path'

const source = process.argv[2] ?? '../terrata-business-intelligence-engine/r_analysis'
const target = join('public', 'r')
rmSync(target, { recursive: true, force: true })
let copied = 0
for (const entry of readdirSync(source)) {
  const figures = join(source, entry, 'figure-gfm')
  if (!entry.endsWith('_files') || !existsSync(figures)) continue
  const report = entry.replace(/_files$/, '')
  mkdirSync(join(target, report), { recursive: true })
  for (const file of readdirSync(figures)) { cpSync(join(figures, file), join(target, report, file)); copied++ }
}
console.log(`${copied} figures copied to ${target}`)
