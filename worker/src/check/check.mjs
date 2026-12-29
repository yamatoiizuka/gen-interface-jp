#!/usr/bin/env node
import { runCheck } from "./cli.mjs";

process.exitCode = await runCheck(process.argv.slice(2), "node check.mjs");
