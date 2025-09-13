"""
TODO: add comments
"""
import re


class Dockerfile(object):

    def __init__(self, dockerfile_path):
        self.__dockerfile_path = dockerfile_path
        self.__dockerfile = None
        self.__envs = {}

    def _parse_dockerfile(self):
        if not self.__dockerfile:
            with open(self.__dockerfile_path, "r") as df:
                self.__dockerfile = [line.strip() for line in df.readlines()]

    def _parse_spaced_envs(self, env_line):
        envs = env_line.split(" ")
        env_name = envs[0]
        env_var = " ".join(envs[1:])
        return {env_name: env_var}

    def _parse_multiline_envs(self, env_line):
        """TODO: Implement this function"""
        env_vars = {}
        is_multiline = False
    
        # Check if this line ends with backslash (continuation)
        line = env_line.rstrip()
        if line.endswith('\\'):
            is_multiline = True
            line = line[:-1].rstrip()  # Remove backslash and trailing whitespace
    
        # Parse key=value pairs
        # Handle quoted values and spaces properly
        i = 0
        while i < len(line):
            # Skip leading whitespace
            while i < len(line) and line[i].isspace():
                i += 1
        
            if i >= len(line):
                break
            
            # Find key
            key_start = i
            while i < len(line) and line[i] not in '= \t':
                i += 1
        
            if i >= len(line) or line[i] != '=':
                # No = found, might be space-separated format, skip
                break
            
            key = line[key_start:i]
            i += 1  # Skip =
        
            # Skip whitespace after =
            while i < len(line) and line[i].isspace():
                i += 1
            
            if i >= len(line):
                env_vars[key] = ""
                break
            
            # Parse value
            value_start = i
            if line[i] in '"\'':
                # Quoted value
                quote_char = line[i]
                i += 1
                value_start = i
                while i < len(line) and line[i] != quote_char:
                    if line[i] == '\\' and i + 1 < len(line):
                        i += 2  # Skip escaped character
                    else:
                        i += 1
            
                if i < len(line):
                    value = line[value_start:i]
                    i += 1  # Skip closing quote
                else:
                    value = line[value_start:]
            else:
                # Unquoted value - goes until space or end of line
                while i < len(line) and not line[i].isspace():
                    i += 1
                value = line[value_start:i]
        
            env_vars[key] = value
    
        return (env_vars, is_multiline)

    def _parse_exec_line(self, exec_line):
        if exec_line:
            command = exec_line[exec_line.find(" ") + 1:]
            # Handle array command
            if command.startswith("[") and command.endswith("]"):
                command = command[1:-1]
                return [sh.strip()[1:-1] for sh in command.split(",")]
            else:  # It's just shell notation
                return [command.strip()]
        return None

    def envs(self):
        if not self.__envs:
            self._parse_dockerfile()

            is_multiline_envs = False
            for dockerfile_line in self.__dockerfile:
                env_vars = {}
                dl = dockerfile_line.strip()
                if is_multiline_envs:
                    (env_vars, is_multiline_envs) = \
                        self._parse_multiline_envs(dl)
                elif dl.startswith("ENV"):
                    # First of all parse single line env variables with
                    # space separator
                    env_vars_line = dl[len("ENV"):].strip()
                    if not re.match("^\\w+=", env_vars_line):
                        env_vars = self._parse_spaced_envs(env_vars_line)
                    else:
                        (env_vars, is_multiline_envs) = \
                            self._parse_multiline_envs(env_vars_line)

                self.__envs.update(env_vars)
        return self.__envs

    def add_copy(self, file_mapping):
        copy_block = []
        for fm in file_mapping:
            src = fm[0]
            dst = fm[1]
            mask = fm[2] if len(fm) > 2 else None
            copy_block.append("COPY %s %s" % (src, dst))
            if mask:
                copy_block.append("RUN chmod %s %s" % (mask, dst))

        if copy_block:
            copy_block = ["# TOW COPY BLOCK FROM MAPPING FILE START"] +\
                copy_block +\
                ["# TOW COPY BLOCK FROM MAPPING FILE END"]

        position = len(self.__dockerfile)

        for i, dockerfile_line in enumerate(self.__dockerfile):
            if dockerfile_line.startswith("FROM") or dockerfile_line.startswith("MAINTAINER"):
                position = i

        position = position + 1
        self.__dockerfile = self.__dockerfile[:position] + copy_block + self.__dockerfile[position:]

    def find_entrypoint_or_cmd(self):
        """ This command find entrypoint or cmd blocks and
        return them in shell style
        """
        cmd = None
        entrypoint = None
        for dockerfile_line in self.__dockerfile:
            if dockerfile_line.startswith("CMD"):
                cmd = dockerfile_line
            elif dockerfile_line.startswith("ENTRYPOINT"):
                entrypoint = dockerfile_line
        return (self._parse_exec_line(entrypoint), self._parse_exec_line(cmd))

    def replace_entrypoint_or_cmd_by_tow_cmd(self, cmd):
        self.__dockerfile = [dockerfile_line
                             for dockerfile_line in self.__dockerfile
                             if (not dockerfile_line.startswith("CMD") and
                                 not dockerfile_line.startswith("ENTRYPOINT"))]

        position = len(self.__dockerfile)
        for i, dockerfile_line in enumerate(self.__dockerfile):
            if dockerfile_line.startswith("EXPOSE"):
                position = i
                break
        self.__dockerfile = self.__dockerfile[:position] + \
            ["ENTRYPOINT %s" % cmd] + self.__dockerfile[position:]

    def save(self, dockerfile_path):
        with open(dockerfile_path, "w+") as df:
            df.write("\n".join(self.__dockerfile))
