[![CI](https://github.com/GiovanniBussi/macports-ci/workflows/CI/badge.svg)](https://github.com/GiovanniBussi/macports-ci/actions?query=workflow%3ACI)

# Installing MacPorts on CI systems

[GitHub Actions](https://docs.github.com/en/actions) is great and allows you to test your [GitHub](https://github.com) projects on OSX.
However, OSX images on GitHub Actions only come with HomeBrew installed.
If, like me, you want to use [MacPorts](https://www.macports.org/),
you should install it on the fly everytime.
For a few projects I am working on I copied around scripts installing MacPorts. I now decided to share here a generic script called `macports-ci` that could be used in multiple projects.
The script is checked frequently on [GitHub Actions](https://github.com/GiovanniBussi/macports-ci/actions),
so you should be able to see from the status image above whether it is working or not.
Pin a reviewed commit in workflows so later changes to the helper cannot change an existing build.

Using the GitHub Action
-----------------------

The recommended interface for new GitHub workflows is the action. The script
interfaces below remain supported.

On a disposable macOS runner with passwordless `sudo`, install MacPorts with no
inputs, then use `port` in subsequent steps:

```yaml
steps:
  - uses: GiovanniBussi/macports-ci@<reviewed-commit>
  - run: sudo port -N install xdrfile
```

The action installs the latest release, runs `selfupdate`, and exports `PATH`
and `COLUMNS` for later steps. It keeps Homebrew by default. Configuration is
optional:

```yaml
steps:
  - uses: actions/checkout@v6
  - uses: GiovanniBussi/macports-ci@<reviewed-commit>
    with:
      sync: tarball
      local-ports: path/to/local/port/dir
  - run: sudo port -N install myport
```

| Input | Default | Description |
| --- | --- | --- |
| `command` | `install` | `install`, `localports`, or `ccache`. |
| `version` | empty (latest) | Initial MacPorts version, such as `2.12.1`. `selfupdate` may upgrade it. |
| `prefix` | `/opt/local` | Absolute installation path. A custom prefix implies a source build. |
| `source` | `'false'` | Set to `'true'` to build MacPorts from source. |
| `sync` | `rsync` | `rsync`, `tarball`, or `github`. |
| `remove-brew` | `'false'` | Set to `'true'` to uninstall Homebrew (experimental). |
| `local-ports` | empty | Local ports directory, relative to the workspace or absolute. With `install`, registers it after installation. Required with `command: localports`. |
| `ccache-save` | `'false'` | With `command: ccache`, set to `'true'` to save the build cache after building. |

Installation inputs apply to `command: install`. Later commands use the `port`
already on `PATH`, including when it was installed at a custom prefix. Check out
your repository before using local Portfiles. To register a tree generated after
installation, use a separate invocation:

```yaml
- uses: GiovanniBussi/macports-ci@<reviewed-commit>
  with:
    command: localports
    local-ports: path/to/generated/ports
```

The action uses the same helper as the standalone script below. Both interfaces
are tested across the macOS smoke matrix, including custom prefixes, local
Portfiles, and ccache. The standalone jobs download the helper at the tested
commit with `curl`, check that it matches the checkout, and execute it directly.

Action versioning
-----------------

The planned release scheme uses three components: `v1.0.0`, `v1.0.1`, and so on.
Increment the patch version for compatible bug fixes, the minor version for
compatible features (for example, `v1.1.0`), and the major version for incompatible
changes (for example, `v2.0.0`). Changes to input names, supported commands, or
promised behavior that require workflow edits belong in a new major version.

Exact release tags stay fixed. A moving major tag such as `v1` will point to the
latest compatible release, so `uses: GiovanniBussi/macports-ci@v1` can receive
fixes automatically. Pin a reviewed commit SHA when you need an immutable
reference. This draft is on `test-action`; release tags have not been created.

Installing MacPorts
-------------------

The standalone script remains supported, both sourced and executed directly.
To source it, put the following commands in your workflow:

     curl -fsSLo macports-ci https://raw.githubusercontent.com/GiovanniBussi/macports-ci/<reviewed-commit>/macports-ci
     source ./macports-ci install

Sourcing exports `PATH` and `COLUMNS` in the current shell. On GitHub Actions the
helper also writes the values to the workflow environment for later steps.

The `source macports-ci install` script can be run with a few options:

     --prefix=/other/prefix
         Install MacPorts in a different location. Default is `/opt/local`.
     --source
         Install MacPorts from source (slower). It is implicit when
         using `--prefix` with a prefix different from `/opt/local`.
     --binary
         Install MacPorts from a pkg (faster, this is the default).
     --version=2.4.1
         Require a specific MacPorts version. Notice that
         MacPorts is anyway updated with a `selfupdate` command.
     --sync=rsync
         Specify sync mode. Mode can be either `rsync`,
         `tarball`, or `github`. The default is `rsync`.
     --keep-brew
         Do not uninstall HomeBrew (currently this is the default)
     --remove-brew
         Uninstall HomeBrew (experimental)
 
 Notice that the `source macports-ci install` script will take care of a number of things, including:
 
 - Uninstalling HomeBrew (only if `--remove-brew` option is used). This is an experimental feature. Notice that
   travis relies on some library installed by HomeBrew so some feature might not work (I noticed a problem in saving caches).
 - Finding which version of OSX you have so as to identify the correct MacPorts image
   when using binary installation from pkg.
 - Trying to use `port selfupdate` multiple times until it succeeds.
 - Setting `COLUMNS=80` in the current shell when sourced, and in later GitHub Actions steps.
 - Prepending the installed prefix's `bin` directory to `PATH` in the current shell when sourced, and in later GitHub Actions steps.
 

Using your local Portfiles
-------------------------------

In case you just need ports to install tools that are used in your project,
you are done. If you want to also setup a 
[local Portfile repository](https://guide.macports.org/chunked/development.local-repositories.html) to test your own Portfiles you might do the following:

     - source macports-ci localports path/to/local/port/dir

After this command, you will be able to install packages described in your local Portfiles using commands such as `port install portname`.
Notice that local Portfiles will take the precedence with respect to official Portfiles.

On a disposable runner this copies the local ports tree to an indexed, readable
directory under `/private/var/tmp` and registers that copy ahead of the default
tree. MacPorts retains its configured unprivileged build user. Local distfiles
must be inside the copied tree. Generate an archive when a recipe needs sources
from a checkout, so MacPorts can unpack them without opening the checkout's
Git repository. The staged tree lives until runner teardown.

Historically, local ports required the tree to be accessible to every user or
MacPorts to build as root (January 2026). From February 23, the helper temporarily
configured builds to run as root. The December 2026 staging fix replaced that
workaround with a readable copy outside the checkout and retained MacPorts'
unprivileged build user.

Enabling ccache
---------------

Ccache could be used to significantly speed up your builds, especially if you build similar sources multiple times. However, notice that it will add an initial slowdown to install ccache itself. This would be more significant if you install on a non-default prefix, such that ccache itself (and its required libraries) are installed from source. Thus, using ccache is not recommended when building on non-default prefix.

In case you want to enable ccache to be available to `port install` commands, you should modify your workflow following these instructions. First, add the following step:

````
  - uses: actions/cache@v5
    with:
        path: ~/.macports-ci-ccache
        key: ccache-macports-${{ matrix.os }}-${{ runner.arch }}-${{ steps.toolchain.outputs.id }}-${{ github.sha }}
        restore-keys: ccache-macports-${{ matrix.os }}-${{ runner.arch }}-${{ steps.toolchain.outputs.id }}-
````    

Follow the smoke workflow to populate the toolchain fingerprint from the installed versions.
This will inform GitHub Actions that there is a directory to be cached. Then, add the following command after you installed MacPorts and before executing `port install` commands:

    - source macports-ci ccache

This will install ccache, retrieve the cache, and make sure ccache is used for compiling further packages.
Finally, add the following command after you executed the relevant `port install` commands:

    - source macports-ci ccache --save

This will store the ccache cache in a place where it can be seen by GitHub Actions. 

With the action, keep the toolchain fingerprint and `actions/cache` step above,
and replace the restore and save helper calls with these steps around your build:

```yaml
- uses: GiovanniBussi/macports-ci@<reviewed-commit>
  with:
    command: ccache
- run: sudo port -N install myport
- uses: GiovanniBussi/macports-ci@<reviewed-commit>
  with:
    command: ccache
    ccache-save: 'true'
```

Restore the GitHub cache before `command: ccache`; save the MacPorts build cache
after the build and before the job ends. The action does not manage GitHub cache
storage itself.

Executing the script in the old way
-------------------

Direct execution with `curl` and `./macports-ci` is supported and tested. On
GitHub Actions, the script exports `PATH` and `COLUMNS` for subsequent steps:

```yaml
- name: Install MacPorts using the standalone script
  run: |
    curl -fsSLo macports-ci https://raw.githubusercontent.com/GiovanniBussi/macports-ci/<reviewed-commit>/macports-ci
    chmod +x ./macports-ci
    ./macports-ci install
- run: sudo port -N install xdrfile
```

Originally the script was designed to be executed as `./macports-ci`, and users
had to set `COLUMNS` and `PATH` themselves. The following example records that
earlier requirement. Outside GitHub Actions, or for commands in the same `run` step, export the
environment yourself after direct execution, or source the helper instead:

````
- export COLUMNS=80
- curl -fsSLo macports-ci https://raw.githubusercontent.com/GiovanniBussi/macports-ci/<reviewed-commit>/macports-ci
- chmod +x ./macports-ci
- ./macports-ci install
- export PATH="/opt/local/bin:$PATH"
````

As of April 30, 2018 it is possible to source the script rather than executing it:
     
     - curl -fsSLo macports-ci https://raw.githubusercontent.com/GiovanniBussi/macports-ci/<reviewed-commit>/macports-ci
     - source ./macports-ci install

As of July 24, 2018, sourcing the script set both `COLUMNS` and `PATH` to the
correct values. Sourcing was therefore recommended at that time, while direct
execution remained supported.

As of July 15, 2020, the helper also exported these variables to subsequent
GitHub Actions steps using `::set-env`. On October 17, 2020, this changed to
[environment files](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#environment-files)
after `::set-env` was deprecated (see
[issue 14](https://github.com/GiovanniBussi/macports-ci/issues/14)). The current
helper uses `GITHUB_ENV` and `GITHUB_PATH`, including when executed directly.

Sourcing from an auxiliary script changes that script's environment. On GitHub
Actions the helper also writes the workflow environment files for later steps;
commands in the parent shell of the same step still need their own exports.


Real life usage
---------------

You can find some sample usage in the workflows of these repositories:

- [plumed/plumed2](http://github.com/plumed/plumed2)
- [plumed/ports](http://github.com/plumed/ports)

Feedbacks
---------

I would like to keep this script up to date and to make it as robust as possible so that other projects can just use it without too much worries.
In case you find any problem or you think you can improve this script, please open an
[issue](https://github.com/GiovanniBussi/macports-ci/issues/new)
or a [pull request](https://github.com/GiovanniBussi/macports-ci/pulls).

Todo
----

There are a few additional improvements that could be implemented:

- Allow users to cache the `/opt/local` directory. I am afraid this is not feasible, since MacPorts also does a number of other things under the hood that are difficult to track (e.g. it adds a new user).
- Make use of `sudo` command optional. Inside `./macports-ci`, need of `sudo` could be detected trying to touch a file in the prefix path.
- Personalize ccache, e.g. allowing the user to specify cache size.


