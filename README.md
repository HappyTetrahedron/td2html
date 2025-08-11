# td2html

A parser for [Tabdown](https://github.com/ultimate-guitar/Tabdown) files, which can parse Tabdown and turn it into HTML or json.


## Usage

The `renderer.py` script can be executed via commandline, and accepts two parameters:

* `-f [filename]` - path of the tabdown file to parse. Required.
* `-o [output_format]` - output format, either `html` or `json`. Optional, defaults to `html`.

The converted file is printed directly to stdout.


`renderer.py` can also be imported and used as a library to parse tabdown files as part of larger applications.

## Server

This repository contains a basic flask server which uses the tabdown parser to serve a directory of `.td` files as json through a simple API.

The following API endpoints exist:

* `GET /` - lists all available tabdown files, including metadata. Returns a list of objects, each object representing a `.td` file. The keys of each object correspond to the metadata contained in the file. An additional key `path` is always available and contains the filename of the source file, sans the `.td` file extension.
* `GET /<path>` - returns the JSON representation of the parsed tabdown file passed in the `path` parameter. The `path` is the filename minus the `.td` extension and corresponds to the `path` property returned by the root endpoint.

The server script accepts the following parameters:
* `-d [data_directory]` - Path of the directory which contains the `.td` files to be served
* `-H [host]` - Host address to bind
* `-p [port]` - Port to bind

## State of implementation

This project is a work-in-progress, and currently, only part of the tabdown spec is supported.
The following list details which part of the spec are implemented to date:

* Chords placed in square brackets above lyric lines
* Chords placed on isolated lines without lyrics
* Lyrics written individually without chords
* Song sections
* Comments (single line and multi-line)
* Metadata (though metadata is not validated in any way)


The following parts of the Tabdown spec are currently *not* supported:

* Variations (neither globally nor inline nor reference)
* Escape characters

Furthermore, the following parts of the program are missing or in need of improvement:

* Error handling and user feedback if invalid tabdown is provided
* Clearly defining the library's interface
* Publishing on pypi as a library ready to be used in dependent software
