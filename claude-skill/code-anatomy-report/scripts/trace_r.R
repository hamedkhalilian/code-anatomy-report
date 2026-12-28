#!/usr/bin/env Rscript
# Run an R program and record how data flows through its own source file. Base R only.
#
#   Rscript trace_r.R PROG.R [--out flow.json] [--setup SETUP.R] [--after SHOW.R] [--no-values] [-- ARGS]
#   Rscript trace_r.R PROG.R --units units.csv        only list the statements for deletion_test.py
#
# --setup runs before PROG and creates what it expects (data, stubs); --after runs behind it,
# for example to print results. Neither is traced. Work in a scratch copy.
# Known limits: one source file; an else-if counts for the line of its first if; changes of a
# part (x$y, x[i]) count for the whole object; code built with eval, parse or data-masking
# (dplyr, with, subset) is not followed inside.
local({   # own scope, so that names of the traced program cannot clash with these
argv <- commandArgs(TRUE); cut <- match("--", argv); extra <- character(0)
if (!is.na(cut)) { extra <- argv[-seq_len(cut)]; argv <- argv[seq_len(cut - 1L)] }
opt <- function(n, d = NULL) { i <- match(n, argv); if (is.na(i)) d else argv[i + 1L] }
SRC <- argv[1L]; OUT <- opt("--out", "flow.json"); NOVAL <- "--no-values" %in% argv
lines <- readLines(SRC, warn = FALSE, encoding = "UTF-8")
exprs <- parse(SRC, keep.source = TRUE, encoding = "UTF-8"); top <- attr(exprs, "srcref")

.ft <- new.env(); .ft$stmt <- list(); .ft$E <- new.env(); .ft$V <- new.env(); .ft$hits <- new.env(); .ft$reg <- new.env(); .ft$units <- list()
head_of <- function(e) if (is.call(e) && is.symbol(e[[1L]])) as.character(e[[1L]]) else ""
ASSIGN <- c("<-", "=", "<<-")
root <- function(x) { while (is.call(x)) x <- if (length(x) > 1L) x[[2L]] else return(NA_character_); if (is.symbol(x)) as.character(x) else if (is.character(x)) x else NA_character_ }

# names a statement reads and writes; function bodies inside it are looked at on their own
scan_names <- function(e) {
  r <- w <- lazy <- heads <- character(0)
  go <- function(e) {
    if (missing(e) || is.null(e)) return(invisible())
    if (is.symbol(e)) { n <- as.character(e); if (nzchar(n)) r <<- c(r, n); return(invisible()) }
    if (!is.call(e)) return(invisible())
    h <- head_of(e); if (nzchar(h)) heads <<- c(heads, h) else go(e[[1L]])
    if (h == "function") return(invisible())
    if (h %in% c("quote", "substitute", "missing", "~", "match.arg", "bquote", "expression")) { lazy <<- c(lazy, all.vars(e)); if (h == "match.arg") r <<- c(r, all.vars(e)); return(invisible()) }
    if (h %in% c("$", "@")) return(go(e[[2L]]))
    if (h %in% c("::", ":::")) return(invisible())
    if (h %in% ASSIGN) { t <- e[[2L]]; w <<- c(w, root(t)); if (is.call(t)) go(t); return(go(e[[3L]])) }
    if (h == "assign" && is.character(e[[2L]])) w <<- c(w, e[[2L]])
    for (i in seq_along(e)[-1L]) if (!identical(e[[i]], quote(expr = ))) go(e[[i]])
  }
  go(e); w <- unique(w[!is.na(w)]); list(r = unique(r), w = w, lazy = unique(lazy), heads = unique(heads))
}

line_of <- function(ref, d) if (is.null(ref)) d else as.integer(ref[1L])
unit <- function(ref, L) if (!is.null(ref)) {
  a <- as.integer(ref[1L]); b <- as.integer(ref[3L])
  if (!nzchar(trimws(substr(lines[a], 1L, ref[5L] - 1L)))) .ft$units[[length(.ft$units) + 1L]] <- c(a, b) }
add_stmt <- function(L, f, sc) { k <- as.character(L); o <- .ft$stmt[[k]]
  .ft$stmt[[k]] <- list(func = f, r = union(o$r, sc$r), w = union(o$w, sc$w), lazy = union(o$lazy, sc$lazy), heads = union(o$heads, sc$heads)); L }
pre <- function(L) as.call(list(ft_pre, L)); is_pre <- function(x) is.call(x) && identical(x[[1L]], ft_pre)

# rewrite: statement -> list of expressions
stmt <- function(e, L, f) {
  h <- head_of(e)
  if (h == "{") return(list(block(e, L, f)))
  if (h == "if") { cond <- list(); x <- e
    add_stmt(L, f, scan_names(e[[2L]]))
    e[[2L]] <- inner(e[[2L]], L, f); for (i in seq_along(e)[-(1:2)]) e[[i]] <- branch(e[[i]], L, f); return(list(pre(L), e)) }
  if (h == "for") { sc <- scan_names(e[[3L]]); v <- as.character(e[[2L]]); sc$w <- union(sc$w, character(0)); add_stmt(L, f, sc)
    e[[3L]] <- inner(e[[3L]], L, f); e[[4L]] <- as.call(c(list(as.name("{"), as.call(list(ft_iter, L, v))), branch_list(e[[4L]], L, f))); return(list(pre(L), e)) }
  if (h == "while") { add_stmt(L, f, scan_names(e[[2L]])); e[[2L]] <- call("{", pre(L), inner(e[[2L]], L, f)); e[[3L]] <- branch(e[[3L]], L, f); return(list(e)) }
  if (h == "repeat") { e[[2L]] <- branch(e[[2L]], L, f); return(list(e)) }
  add_stmt(L, f, scan_names(e)); nm <- if (h %in% ASSIGN && head_of(e[[3L]]) == "function") root(e[[2L]]) else NULL
  list(pre(L), inner(e, L, f, nm))
}
branch_list <- function(e, L, f) if (head_of(e) == "{") as.list(block(e, L, f))[-1L] else if (head_of(e) %in% c("next", "break")) list(e) else stmt(e, L, f)
branch <- function(e, L, f) if (head_of(e) == "{") block(e, L, f) else if (head_of(e) == "if") { x <- stmt(e, L, f); x[[2L]] } else if (head_of(e) %in% c("next", "break")) e else as.call(c(list(as.name("{")), more(e, L, f)))
more <- function(e, L, f) { s <- .ft$stmt[[as.character(L)]]; x <- stmt(e, L, f); if (is_pre(x[[1L]])) x[-1L] else x }
block <- function(e, L, f) { ref <- attr(e, "srcref"); out <- list(as.name("{"))
  for (i in seq_along(e)[-1L]) { l <- line_of(ref[[i]], L); unit(ref[[i]], l); out <- c(out, stmt(e[[i]], l, f)) }
  as.call(out) }
# functions and return() inside an expression
inner <- function(e, L, f, nm = NULL) {
  if (!is.call(e)) return(e)
  h <- head_of(e)
  if (h == "function") { n <- if (is.null(nm)) paste0("function at line ", L) else nm
    l <- line_of(attr(e, "srcref"), L); b <- e[[3L]]
    b <- if (head_of(b) == "{") block(b, L, n) else { L2 <- L; as.call(c(list(as.name("{")), more_body(b, L2, n))) }
    e[[3L]] <- as.call(list(ft_call, n, quote(environment()), b)); if (length(e) > 3L) e[[4L]] <- NULL; return(e) }
  if (h == "return") { if (length(e) > 1L) e[[2L]] <- if (head_of(e[[2L]]) == "invisible") inner(e[[2L]], L, f) else as.call(list(ft_ret, inner(e[[2L]], L, f))); return(e) }
  if (h %in% c("quote", "substitute", "~", "bquote", "expression")) return(e)
  for (i in seq_along(e)[-1L]) if (!identical(e[[i]], quote(expr = )) && is.call(e[[i]])) e[[i]] <- inner(e[[i]], L, f, if (h %in% ASSIGN && i == 3L) nm)
  e }
# one-line function without braces: a statement of its own, id "line:name"
more_body <- function(b, L, n) { id <- paste0(L, "b"); add_stmt(id, n, scan_names(b)); list(pre(id), inner(b, L, n)) }

# ---- run time ---------------------------------------------------------------
key <- function(env) if (identical(env, globalenv())) "G" else format(env)
new_rec <- function(env, name) list2env(list(env = env, name = name, cur = NULL, pend = NULL, last = new.env(), last_line = NULL), new.env())
ty <- function(v) { d <- dim(v); if (is.data.frame(v)) return(sprintf("data.frame[%d x %d]", d[1L], d[2L])); if (!is.null(d)) return(sprintf("%s matrix[%s]", typeof(v), paste(d, collapse = " x ")))
  if (inherits(v, "Date")) return(if (length(v) == 1L) "Date" else sprintf("Date[%d]", length(v))); if (is.null(v)) return("NULL"); if (is.factor(v)) return(sprintf("factor[%d]", length(v)))
  t <- if (is.list(v)) "list" else class(v)[1L]; if (length(v) == 1L && !is.list(v)) { if (is.na(v)) paste0("NA (", t, ")") else t } else sprintf("%s[%d]", t, length(v)) }
edge <- function(a, b, v, kind, type = "") { k <- paste(a, b, v, kind, sep = "\r"); o <- .ft$E[[k]]; .ft$E[[k]] <- list(a = a, b = b, v = v, kind = kind, n = (if (is.null(o)) 0L else o$n) + 1L, type = union(o$type, type[nzchar(type)])) }
see <- function(f, v, x) { k <- paste(f, v, sep = "\r"); o <- .ft$V[[k]]; if (is.null(o)) o <- list(func = f, name = v, types = character(0), count = 0L, lo = NULL, hi = NULL, ex = character(0))
  o$count <- o$count + 1L; o$types <- union(o$types, ty(x)); if (!NOVAL) { q <- if (is.numeric(x) && is.null(dim(x)) && !is.factor(x)) x[is.finite(x)] else numeric(0)
    if (length(q)) { o$lo <- min(o$lo, q); o$hi <- max(o$hi, q) } else if (length(o$ex) < 3L && is.atomic(x) && length(x)) o$ex <- union(o$ex, substr(paste(format(utils::head(x, 3L)), collapse = ", "), 1L, 45L)) }
  .ft$V[[k]] <- o }
rec_of <- function(env) .ft$reg[[key(env)]]
find <- function(v, env) { while (!identical(env, emptyenv())) { if (exists(v, envir = env, inherits = FALSE)) return(env); if (identical(env, globalenv())) return(NULL); env <- parent.env(env) }; NULL }
settle <- function(r) { p <- r$pend; if (is.null(p)) return(invisible()); r$pend <- NULL
  for (q in p$reads) { x <- tryCatch(get(q$v, envir = q$env, inherits = FALSE), error = function(e) NULL)
    if (is.function(x)) next
    edge(q$from, p$id, q$v, "data", if (is.null(q$type)) ty(x) else q$type)
    if (is.null(q$type)) { rr <- rec_of(q$env); if (!is.null(rr)) { rr$last[[q$v]]$type <- ty(x); see(rr$name, q$v, x); a <- rr$last[[q$v]]$arg; if (!is.null(a)) .ft$E[[a]]$type <- union(.ft$E[[a]]$type, ty(x)) } } }
  s <- .ft$stmt[[p$id]]
  for (v in s$w) { e <- find(v, r$env); if (is.null(e)) next; x <- tryCatch(get(v, envir = e, inherits = FALSE), error = function(e) NULL); if (is.function(x)) next
    rr <- rec_of(e); if (is.null(rr)) next; rr$last[[v]] <- list(id = p$id, type = ty(x)); see(rr$name, v, x) } }
ft_pre <- function(L) { env <- parent.frame(); r <- rec_of(env); id <- as.character(L); if (is.null(r)) return(invisible()); settle(r)
  r$cur <- id; .ft$hits[[id]] <- (if (is.null(.ft$hits[[id]])) 0L else .ft$hits[[id]]) + 1L; s <- .ft$stmt[[id]]; reads <- list()
  for (v in setdiff(s$r, s$lazy)) { e <- find(v, env); if (is.null(e)) next; rr <- rec_of(e); l <- if (!is.null(rr)) rr$last[[v]]; if (is.null(l)) next; reads[[length(reads) + 1L]] <- list(v = v, env = e, from = l$id, type = l$type) }
  r$pend <- list(id = id, reads = reads); invisible() }
ft_iter <- function(L, v) { env <- parent.frame(); r <- rec_of(env); if (is.null(r)) return(invisible()); settle(r); x <- get(v, envir = env); r$last[[v]] <- list(id = as.character(L), type = ty(x)); see(r$name, v, x); invisible() }
ft_ret <- function(x) { r <- rec_of(parent.frame()); force(x); if (!is.null(r)) r$ret <- list(type = ty(x), x = x); x }
ft_call <- function(name, env, body) {
  fr <- sys.frames(); n <- which(vapply(fr, identical, NA, env)); up <- NULL
  if (length(n)) { p <- sys.parents()[n[length(n)]]; while (p > 0L && is.null(up)) { up <- rec_of(fr[[p]]); p <- sys.parents()[p] }; if (is.null(up)) up <- .ft$reg[["G"]] }
  k <- key(env); r <- new_rec(env, name); .ft$reg[[k]] <- r; me <- paste0("in:", name)
  fm <- setdiff(names(formals(sys.function(n[length(n)]))), "..."); from <- if (is.null(up$cur)) "args" else up$cur
  for (v in fm) { d <- tryCatch(eval(call("missing", as.name(v)), env), error = function(e) FALSE); a <- if (d) "default" else from
    has_default <- !identical(formals(sys.function(n[length(n)]))[[v]], quote(expr = )); if (d && !has_default) next
    edge(a, me, v, "arg"); r$last[[v]] <- list(id = me, type = NULL, arg = paste(a, me, v, "arg", sep = "\r")) }
  if (!length(fm)) edge(from, me, "call", "arg")
  done <- FALSE
  on.exit({ settle(r); if (!is.null(r$cur) && !done) { edge(r$cur, from, "return", "return", if (is.null(r$ret)) "" else r$ret$type); if (!is.null(r$ret)) see(name, "return", r$ret$x) }; rm(list = k, envir = .ft$reg) })
  v <- withVisible(body); x <- v$value; settle(r); done <- TRUE; if (!is.null(r$cur)) edge(r$cur, from, "return", "return", ty(x)); see(name, "return", x)
  if (v$visible) x else invisible(x) }

prog <- list(); for (i in seq_along(exprs)) { L <- line_of(top[[i]], 1L); unit(top[[i]], L); prog[[i]] <- list(L = L, e = stmt(exprs[[i]], L, "<module>")) }
if (!is.null(opt("--units"))) { u <- unique(do.call(rbind, .ft$units)); u <- u[order(u[, 1L], -u[, 2L]), , drop = FALSE]
  u <- u[!duplicated(u[, 1L]), , drop = FALSE]; write.csv(data.frame(start = u[, 1L], end = u[, 2L]), opt("--units"), row.names = FALSE); quit(status = 0) }

assign("commandArgs", function(trailingOnly = FALSE) if (trailingOnly) extra else c("Rscript", SRC, extra), envir = globalenv())
G <- new_rec(globalenv(), "<module>"); .ft$reg[["G"]] <- G
if (!is.null(opt("--setup"))) { sys.source(opt("--setup"), envir = globalenv())
  for (v in setdiff(ls(globalenv()), "commandArgs")) { x <- get(v, envir = globalenv()); if (!is.function(x)) G$last[[v]] <- list(id = "setup", type = ty(x)) } }
buf <- tempfile(); sink(buf, split = FALSE); err <- ""; t0 <- proc.time()[[3L]]
res <- tryCatch({ for (p in prog) { e <- p$e; for (j in seq_along(e)) { v <- withVisible(eval(e[[j]], globalenv())); if (j == length(e) && v$visible) print(v$value) } }; settle(G); 0L }, error = function(e) { err <<- conditionMessage(e); 1L })
secs <- proc.time()[[3L]] - t0
if (res == 0L && !is.null(opt("--after"))) sys.source(opt("--after"), envir = globalenv())
sink(); shown <- readLines(buf, warn = FALSE)
PR <- c("cat", "print", "message", "writeLines"); PL <- c("plot", "hist", "barplot", "boxplot", "image", "matplot", "lines", "points", "legend", "abline", "grid"); WR <- c("write.csv", "write.table", "saveRDS", "write.csv2", "writeLines"); RD <- c("read.csv", "read.csv2", "read.table", "readRDS", "readLines", "scan", "read_excel", "fread", "load"); VW <- "View"
for (id in ls(.ft$hits)) { h <- .ft$stmt[[id]]$heads; n <- .ft$hits[[id]]; put <- function(a, b, v) { edge(a, b, v, "io"); k <- paste(a, b, v, "io", sep = "\r"); .ft$E[[k]]$n <- n }
  if (any(h %in% PR)) put(id, "stdout", "text"); if (any(h %in% PL)) put(id, "plot", "drawing"); if (any(h %in% WR)) put(id, "outfile", "data"); if (any(h %in% VW)) put(id, "viewer", "table"); if (any(h %in% RD)) put("infile", id, "data"); if ("commandArgs" %in% h) put("args", id, "arguments") }
LAB <- c(stdout = "standard output", plot = "plot", outfile = "output file", viewer = "data viewer", infile = "input file", args = "arguments", default = "default values", setup = "prepared data")
J <- function(x) { if (is.null(x) || (length(x) == 1L && is.na(x))) return("null"); if (is.list(x)) { if (is.null(names(x))) return(paste0("[", paste(vapply(x, J, ""), collapse = ","), "]")); return(paste0("{", paste(sprintf("%s:%s", vapply(names(x), J, ""), vapply(x, J, "")), collapse = ","), "}")) }
  if (is.character(x)) { x <- gsub("\\\\", "\\\\\\\\", enc2utf8(x)); x <- gsub("\"", "\\\\\"", x); x <- gsub("\n", "\\\\n", x); x <- gsub("\t", "\\\\t", x); x <- gsub("\r", "", x); x <- gsub("[[:cntrl:]]", "", x); return(paste0("\"", x, "\"")) }
  if (is.logical(x)) return(if (x) "true" else "false"); format(x, digits = 15, scientific = FALSE, trim = TRUE) }
ln <- function(id) as.integer(sub("b$", "", id)); isst <- function(id) grepl("^[0-9]+b?$", id)
ed <- lapply(sort(ls(.ft$E)), function(k) .ft$E[[k]]); ids <- sort(unique(c(ls(.ft$hits), unlist(lapply(ed, function(e) c(e$a, e$b))))))
nodes <- lapply(ids, function(i) if (isst(i)) list(id = i, kind = "statement", func = .ft$stmt[[i]]$func, line = ln(i), text = trimws(if (grepl("b$", i)) sub("^.*?function", "function", lines[ln(i)]) else lines[ln(i)])) else if (startsWith(i, "in:")) list(id = i, kind = "entry", func = substring(i, 4L), line = NULL, text = paste0(substring(i, 4L), "()")) else list(id = i, kind = "io", func = NULL, line = NULL, text = LAB[[i]]))
edges <- lapply(ed, function(e) list(from = e$a, to = e$b, var = e$v, kind = e$kind, count = e$n, type = paste(sort(unique(e$type)), collapse = "|"), loop = isst(e$a) && isst(e$b) && e$kind == "data" && .ft$stmt[[e$a]]$func == .ft$stmt[[e$b]]$func && ln(e$a) >= ln(e$b)))
never <- sort(setdiff(ln(names(.ft$stmt)), ln(ls(.ft$hits)))); H <- as.list(vapply(ids[isst(ids)], function(i) { n <- .ft$hits[[i]]; if (is.null(n)) 0L else n }, 0L))
vars <- lapply(sort(ls(.ft$V)), function(k) { o <- .ft$V[[k]]; list(func = o$func, name = o$name, types = as.list(o$types), count = o$count, lo = o$lo, hi = o$hi, examples = as.list(o$ex)) })
sha <- tryCatch(sub(" .*", "", system2("sha256sum", shQuote(SRC), stdout = TRUE)), error = function(e) "")
writeLines(J(list(source = basename(SRC), sha256 = sha, language = paste("R", getRversion()), evidence = "MEASURED", truncated = FALSE, run = list(command = paste(c("Rscript", SRC, extra), collapse = " "), exit = res, error = err, seconds = round(secs, 3), stdout = paste0(paste(shown, collapse = "\n"), if (length(shown)) "\n" else "")),
  nodes = nodes, edges = edges, hits = H, never_ran = as.list(never), vars = vars)), OUT, useBytes = TRUE)
if (length(shown)) cat(shown, sep = "\n")
message(sprintf("[trace] exit %d %s | %d nodes, %d edges, never ran: %s", res, err, length(nodes), length(edges), paste(never, collapse = ", ")))
})
