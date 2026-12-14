// PDFKit bridge, run through `osascript -l JavaScript`.
//
//   merge.js OUTPUT FILTER INPUT [INPUT ...]
//
// Writes the merged document to OUTPUT. When FILTER is a .qfilter path, also writes a
// compressed copy to OUTPUT.small. Prints "ok", or "bad N" where N is the zero-based
// position of an input that is damaged or password-protected.
ObjC.import('Quartz');

const fileURL = path => $.NSURL.fileURLWithPath(path);
const openPDF = path => $.PDFDocument.alloc.initWithURL(fileURL(path));

function run(argv) {
  const [output, filterPath, ...inputs] = argv;
  const merged = $.PDFDocument.alloc.init;
  const sources = []; // pages borrow from their source, so keep every source alive
  for (let i = 0; i < inputs.length; i++) {
    const source = openPDF(inputs[i]);
    if (source.isNil() || source.isLocked) return `bad ${i}`;
    sources.push(source);
    for (let page = 0; page < source.pageCount; page++) {
      merged.insertPageAtIndex(source.pageAtIndex(page), merged.pageCount);
    }
  }
  if (!merged.writeToFile(output)) return 'write failed';
  return filterPath === '' ? 'ok' : compress(output, filterPath);
}

// A Quartz filter re-encodes embedded images, including scans that are already JPEG.
function compress(path, filterPath) {
  const filter = $.QuartzFilter.quartzFilterWithURL(fileURL(filterPath));
  if (filter.isNil()) return 'filter missing';
  const options = $.NSMutableDictionary.alloc.init;
  options.setObjectForKey(filter, 'QuartzFilter');
  return openPDF(path).writeToFileWithOptions(`${path}.small`, options) ? 'ok' : 'write failed';
}
