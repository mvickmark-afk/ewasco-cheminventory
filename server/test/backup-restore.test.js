import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {spawn, spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import pg from 'pg';

const databaseUrl=process.env.TEST_DATABASE_URL;
const root=fileURLToPath(new URL('../',import.meta.url));
const exe=name=>process.platform==='win32'?`${name}.exe`:name;

// Operators may point PG_BIN_DIR at a client whose major version matches the
// server; otherwise the binary has to be on PATH.
const resolveBinary=name=>{
  const dir=process.env.PG_BIN_DIR;
  if(dir){
    const candidate=path.join(dir,exe(name));
    if(spawnSync(candidate,['--version']).status===0)return candidate;
  }
  return spawnSync(exe(name),['--version']).status===0?exe(name):null;
};

const pgDump=resolveBinary('pg_dump');
const pgRestore=resolveBinary('pg_restore');
const skipReason=!databaseUrl
  ?'TEST_DATABASE_URL is not configured'
  :(!pgDump||!pgRestore)
    ?'pg_dump/pg_restore are not available to the test process'
    :false;

const runScript=(script,args=[],extraEnv={})=>new Promise((resolve,reject)=>{
  const child=spawn(process.execPath,[script,...args],{
    cwd:root,
    env:{...process.env,...extraEnv},
    stdio:['ignore','pipe','pipe'],
    windowsHide:true
  });
  let stdout='',stderr='';
  child.stdout.on('data',chunk=>{stdout+=chunk});
  child.stderr.on('data',chunk=>{stderr+=chunk});
  child.on('error',reject);
  child.on('close',code=>{
    const events=stdout
      .split('\n')
      .map(line=>line.trim())
      .filter(Boolean)
      .map(line=>{try{return JSON.parse(line)}catch{return null}})
      .filter(Boolean);
    resolve({code,stdout,stderr,events,last:events.at(-1)});
  });
});

const sha256=async file=>new Promise((resolve,reject)=>{
  const hash=crypto.createHash('sha256');
  createReadStream(file)
    .on('error',reject)
    .on('data',chunk=>hash.update(chunk))
    .on('end',()=>resolve(hash.digest('hex')));
});

test('backup and restore produce a verified, restorable archive',{skip:skipReason,timeout:180000},async t=>{
  const pool=new pg.Pool({connectionString:databaseUrl});
  const backupDir=await fs.mkdtemp(path.join(os.tmpdir(),'ewasco-backup-'));
  const markerId=`BACKUP-VERIFY-${crypto.randomUUID()}`;
  const orgName=`Backup Verify ${crypto.randomUUID()}`;
  let orgId=null;

  // CI exports TEST_DATABASE_URL only, so every spawned script gets the URL
  // explicitly instead of inheriting an operator's shell environment.
  const scriptEnv=extra=>({
    DATABASE_URL:databaseUrl,
    ...(process.env.PG_BIN_DIR?{PG_BIN_DIR:process.env.PG_BIN_DIR}:{}),
    ...extra
  });

  try{
    const migration=await runScript('src/migrate.js',[],scriptEnv());
    assert.equal(migration.code,0,migration.stderr||migration.stdout);

    const organization=await pool.query(
      'INSERT INTO organizations(name) VALUES($1) ON CONFLICT(name) DO UPDATE SET name=EXCLUDED.name RETURNING id',
      [orgName]
    );
    orgId=organization.rows[0].id;
    await pool.query(
      "INSERT INTO records(id,organization_id,entity,data) VALUES($1,$2,'settings',$3)",
      [markerId,orgId,JSON.stringify({marker:markerId})]
    );

    const env=scriptEnv({BACKUP_DIR:backupDir});

    const backup=await runScript('scripts/backup-db.mjs',[],env);
    assert.equal(backup.code,0,backup.stderr||backup.stdout);
    assert.equal(backup.last.event,'backup_completed');

    const dumpFile=path.join(backupDir,backup.last.file);
    const manifestFile=`${dumpFile}.manifest.json`;
    const manifest=JSON.parse(await fs.readFile(manifestFile,'utf8'));

    assert.equal(manifest.formatVersion,1);
    assert.equal(manifest.scope.includesDatabase,true);
    assert.equal(manifest.scope.includesUploadedFiles,false);
    assert.equal(manifest.file.bytes,(await fs.stat(dumpFile)).size);
    assert.equal(manifest.file.sha256,await sha256(dumpFile));

    const verify=await runScript('scripts/verify-backup.mjs',[
      `--file=${dumpFile}`,
      `--expect-record=${markerId}`
    ],env);
    assert.equal(verify.code,0,verify.stderr||verify.stdout);
    assert.equal(verify.last.event,'verify_passed');
    assert.equal(verify.last.tables.missing.length,0);
    assert.equal(verify.last.tables.unexpected.length,0);
    assert.equal(verify.last.expectedRecordFound,true);
    assert.equal(verify.last.schemaMigrations.source.count,verify.last.schemaMigrations.restored.count);

    await t.test('a corrupted archive is rejected before any restore',async()=>{
      const tamperedSrc=path.join(backupDir,'tampered.dump');
      await fs.copyFile(dumpFile,tamperedSrc);
      await fs.copyFile(manifestFile,`${tamperedSrc}.manifest.json`);
      const buffer=await fs.readFile(tamperedSrc);
      buffer[buffer.length-1]=buffer[buffer.length-1]^0xff;
      await fs.writeFile(tamperedSrc,buffer);

      const result=await runScript('scripts/verify-backup.mjs',[`--file=${tamperedSrc}`],env);
      assert.equal(result.code,1,'Tampered archive must fail verification');
      assert.equal(result.last.event,'verify_failed');
      assert.match(result.last.error,/Checksum mismatch/);
    });
  }finally{
    await pool.query('DELETE FROM records WHERE id=$1',[markerId]).catch(()=>{});
    await pool.query('DELETE FROM organizations WHERE name=$1',[orgName]).catch(()=>{});
    await pool.end().catch(()=>{});
    await fs.rm(backupDir,{recursive:true,force:true}).catch(()=>{});
  }
});
