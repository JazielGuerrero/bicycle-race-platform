import { Workspace } from "../../features/organiser/Workspace";
import { NewEdition } from "../../features/organiser/NewEdition";
import { Identities } from "../../features/organiser/Identities";
import { ManageEdition } from "../../features/organiser/ManageEdition";
interface Props {
  path: string;
}
const OrganiserPage = ({ path }: Props) =>
  path === "/organiser/identities" ? (
    <Identities />
  ) : path === "/organiser/editions" ? (
    <Workspace />
  ) : path === "/organiser/editions/new" ? (
    <NewEdition />
  ) : (
    <ManageEdition key={path} identifier={path.split("/").at(-1)!} />
  );
export { OrganiserPage };
