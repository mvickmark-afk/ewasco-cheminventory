#!/usr/bin/env node
// Restores a backup into a throwaway database and proves the result is usable,
// then drops it. This is the restore drill: it never writes to the source
// database and never touches production data.
import 'dotenv/config';
import crypto from 'node:crypto';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import {spawn} from 'node:child_process';
import pg from 'pg';

const SCRIPT='verify-backup';
const log=obj=>console.log(JSON.stringify(obj));
const die=(message,code=1)=>{log({event:'verify_failed',script:SCRIPT,error:message});process.exit(code)};

const args=process.argv.slice(2);
const keepTemp=args.includes('--keep');
const strictCounts=args.includes('--strict-counts');
const fileArg=args.find(value=>value.startsWith('--file='))?.slice('--file='.length)
  ||(args.includes('--file')?args[args.indexOf('--file')+1]:null);
// Proves that data survived the round trip, not just the schema.
const expectRecord=args.find(value=>value.startsWith('--expect-record='))?.slice('--expect-record='.length)||null;

const databaseUrl=process.env.DATABASE_URL;
if(!databaseUrl||!databaseUrl.trim())die('DATABASE_URL is required');

const exe=name=>process.platform==='win32'?`${name}.exe`:name;
const resolveBinary=name=>{
  const dir=process.env.PG_BIN_DIR;
  if(dir){
    const candidate=path.join(dir,exe(name));
    if(fs.existsSync(candidate))return candidate;
  }
  return exe(name);
};
const pgRestore=resolveBinary('pg_restore');

const connectionEnv=url=>{
  const parsed=new URL(url);
  const env={
    PGHOST:parsed.hostname,
    PGPORT:parsed.port||'5432',
    PGUSER:decodeURIComponent(parsed.username),
    PGDATABASE:decodeURIComponent(parsed.pathname.slice(1))
  };
  if(parsed.password)env.PGPASSWORD=decodeURIComponent(parsed.password);
  const sslmode=parsed.searchParams.get('sslmode');
  if(sslmode)env.PGSSLMODE=sslmode;
  return env;
};

const pgClientConfig=(url,database)=>{
  const parsed=new URL(url);
  const config={
    host:parsed.hostname,
    port:Number(parsed.port||5432),
    user:decodeURIComponent(parsed.username),
    database
  };
  if(parsed.password)config.password=decodeURIComponent(parsed.password);
  const sslmode=parsed.searchParams.get('sslmode');
  if(sslmode==='require'||sslmode==='verify-full')config.ssl={rejectUnauthorized:sslmode==='verify-full'};
  return config;
};

const run=(binary,argsToRun)=>
  new Promise((resolve,reject)=>{
    const child=spawn(binary,argsToRun,{env:process.env,stdio:['ignore','pipe','pipe'],windowsHide:true});
    let stdout='',stderr='';
    child.stdout.on('data',chunk=>{stdout+=chunk});
    child.stderr.on('data',chunk=>{stderr+=chunk});
    child.on('error',reject);
    child.on('close',code=>resolve({code,stdout,stderr}));
  });

const sha256File=file=>
  new Promise((resolve,reject)=>{
    const hash=crypto.createHash('sha256');
    fs.createReadStream(file)
      .on('error',reject)
      .on('data',chunk=>hash.update(chunk))
      .on('end',()=>resolve(hash.digest('hex')));
  });

const quoteIdent=value=>{
  if(!/^[a-z0-9_]+$/.test(value))throw new Error(`Unsafe identifier: ${value}`);
  return `"${value}"`;
};

const backupDir=path.resolve(process.env.BACKUP_DIR||path.join(process.cwd(),'backups'));
const uploadsDir=path.resolve(process.env.UPLOAD_DIR||path.join(process.cwd(),'uploads'));

let dumpFile;
if(fileArg){
  dumpFile=path.resolve(fileArg);
}else{
  const candidates=(await fsp.readdir(backupDir).catch(()=>[]))
    .filter(name=>name.endsWith('.dump'))
    .sort()
    .reverse();
  if(!candidates.length)die(`No .dump files found in ${backupDir}; pass --file=<path>`);
  dumpFile=path.join(backupDir,candidates[0]);
}
if(!fs.existsSync(dumpFile))die(`Backup file not found: ${dumpFile}`);

const warnings=[];
const manifestFile=`${dumpFile}.manifest.json`;
let manifest=null;
try{
  manifest=JSON.parse(await fsp.readFile(manifestFile,'utf8'));
}catch{
  warnings.push('No readable manifest next to the dump; checksum could not be cross-checked');
}

if(manifest){
  if(manifest.formatVersion!==2)warnings.push(`Unexpected manifest formatVersion: ${manifest.formatVersion}`);
  const actual=await sha256File(dumpFile);
  if(manifest.file?.sha256&&manifest.file.sha256!==actual){
    die(`Checksum mismatch: manifest has ${manifest.file.sha256}, file is ${actual}`);
  }
  const {size}=await fsp.stat(dumpFile);
  if(manifest.file?.bytes!==undefined&&manifest.file.bytes!==size){
    die(`Size mismatch: manifest has ${manifest.file.bytes}, file is ${size}`);
  }
}

const parsedSource=new URL(databaseUrl);
const sourceDatabase=decodeURIComponent(parsedSource.pathname.slice(1));
const tempDatabase=`ewasco_restore_${Date.now().toString(36)}`;
if(tempDatabase===sourceDatabase)die('Refusing to restore over the source database');

Object.assign(process.env,connectionEnv(databaseUrl));

const toc=await run(pgRestore,['--list',dumpFile]);
if(toc.code!==0)die(`Archive is not readable by pg_restore: ${(toc.stderr||toc.stdout).trim()}`);
const archiveEntries=toc.stdout.split('\n').filter(line=>line&&!line.startsWith(';')).length;

const maintenanceDatabase=process.env.PG_MAINTENANCE_DB||'postgres';
const maintenance=new pg.Client(pgClientConfig(databaseUrl,maintenanceDatabase));
await maintenance.connect();

let restored=null;
let report=null;
try{
  await maintenance.query(`CREATE DATABASE ${quoteIdent(tempDatabase)}`);

  const restore=await run(pgRestore,[
    '--dbname',tempDatabase,
    '--no-owner',
    '--no-privileges',
    '--exit-on-error',
    '--single-transaction',
    dumpFile
  ]);
  if(restore.code!==0)throw new Error(`pg_restore exited ${restore.code}: ${(restore.stderr||restore.stdout).trim()}`);

  const source=new pg.Client({connectionString:databaseUrl});
  restored=new pg.Client(pgClientConfig(databaseUrl,tempDatabase));
  await Promise.all([source.connect(),restored.connect()]);

  const tablesOf=async client=>(await client.query(
    "SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE' ORDER BY table_name"
  )).rows.map(row=>row.table_name);

  const sourceTables=await tablesOf(source);
  const restoredTables=await tablesOf(restored);
  const missing=sourceTables.filter(name=>!restoredTables.includes(name));
  const unexpected=restoredTables.filter(name=>!sourceTables.includes(name));

  const migrationOf=async client=>{
    const count=await client.query('SELECT count(*)::int count FROM schema_migrations');
    const latest=await client.query('SELECT version FROM schema_migrations ORDER BY applied_at DESC, version DESC LIMIT 1');
    return {count:count.rows[0].count,latest:latest.rows[0]?.version??null};
  };
  const sourceMigrations=await migrationOf(source);
  const restoredMigrations=await migrationOf(restored);

  const uploadedFiles=manifest?.files??[];
  const fileFailures=[];
  for(const entry of uploadedFiles){
    if(entry.present===false)continue;
    const source=path.join(uploadsDir,entry.stored_name);
    if(!fs.existsSync(source)){
      fileFailures.push({stored_name:entry.stored_name,sha256:entry.sha256,error:'Uploaded file is missing from the uploads directory'});
      continue;
    }
    const hash=await sha256File(source);
    const size=fs.statSync(source).size;
    if(entry.sha256&&hash!==entry.sha256)fileFailures.push({stored_name:entry.stored_name,sha256:entry.sha256,actual:hash,error:'Uploaded file checksum mismatch'});
    if(Number(entry.size)!==size)fileFailures.push({stored_name:entry.stored_name,size,expected:Number(entry.size),error:'Uploaded file size mismatch'});
  }

  const sequence=await restored.query("SELECT 1 FROM pg_class WHERE relkind='S' AND relname='lims_sample_number_seq'");

  let recordFound=null;
  if(expectRecord){
    const found=await restored.query('SELECT 1 FROM records WHERE id=$1 LIMIT 1',[expectRecord]);
    recordFound=found.rowCount>0;
  }

  const countMismatches=[];
  if(strictCounts&&!missing.length&&!unexpected.length){
    for(const table of sourceTables){
      const [a,b]=await Promise.all([
        source.query(`SELECT count(*)::int count FROM ${quoteIdent(table)}`),
        restored.query(`SELECT count(*)::int count FROM ${quoteIdent(table)}`)
      ]);
      if(a.rows[0].count!==b.rows[0].count){
        countMismatches.push({table,source:a.rows[0].count,restored:b.rows[0].count});
      }
    }
  }

  const failures=[];
  for(const failure of fileFailures)failures.push(failure);
  if(missing.length)failures.push(`Restored database is missing tables: ${missing.join(', ')}`);
  if(unexpected.length)failures.push(`Restored database has unexpected tables: ${unexpected.join(', ')}`);
  if(!sequence.rowCount)failures.push('Restored database is missing sequence lims_sample_number_seq');
  if(expectRecord&&!recordFound)failures.push(`Expected record ${expectRecord} is missing from the restored database`);
  if(sourceMigrations.count!==restoredMigrations.count)failures.push(`schema_migrations count differs: source ${sourceMigrations.count}, restored ${restoredMigrations.count}`);
  if(sourceMigrations.latest!==restoredMigrations.latest)failures.push(`Latest migration differs: source ${sourceMigrations.latest}, restored ${restoredMigrations.latest}`);
  if(countMismatches.length)failures.push(`Row counts differ in ${countMismatches.length} table(s)`);

  report={
    event:failures.length?'verify_failed':'verify_passed',
    script:SCRIPT,
    file:path.basename(dumpFile),
    bytes:(await fsp.stat(dumpFile)).size,
    sha256:manifest?.file?.sha256??null,
    archiveEntries,
    sourceDatabase,
    restoreDatabase:tempDatabase,
    tables:{source:sourceTables.length,restored:restoredTables.length,missing,unexpected},
    schemaMigrations:{source:sourceMigrations,restored:restoredMigrations},
    strictCounts,
    countMismatches,
    expectedRecord:expectRecord,
    expectedRecordFound:recordFound,
    warnings,
    files:{entries:uploadedFiles,fileFailures},
    failures
  };

  await source.end();
  if(failures.length){
    log(report);
    process.exitCode=1;
  }else{
    log(report);
  }
}catch(error){
  log({event:'verify_failed',script:SCRIPT,file:path.basename(dumpFile),error:error.message,warnings});
  process.exitCode=1;
}finally{
  if(restored)await restored.end().catch(()=>{});
  if(keepTemp){
    log({event:'verify_temp_kept',script:SCRIPT,database:tempDatabase});
  }else{
    try{
      await maintenance.query('SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=$1 AND pid<>pg_backend_pid()',[tempDatabase]);
      await maintenance.query(`DROP DATABASE IF EXISTS ${quoteIdent(tempDatabase)}`);
    }catch(error){
      console.error(JSON.stringify({event:'verify_cleanup_failed',script:SCRIPT,database:tempDatabase,error:error.message}));
      process.exitCode=1;
    }
  }
  await maintenance.end().catch(()=>{});
}
